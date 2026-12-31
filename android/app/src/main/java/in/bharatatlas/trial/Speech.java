package in.bharatatlas.trial;

import android.app.AlertDialog;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.media.AudioAttributes;
import android.media.AudioFocusRequest;
import android.media.AudioManager;
import android.os.Bundle;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.SystemClock;
import android.speech.tts.TextToSpeech;
import android.speech.tts.UtteranceProgressListener;
import android.speech.tts.Voice;

import org.json.JSONException;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

/** The voice of the phone. Other sound goes down for each phrase; during a call there is silence. The texts are never written to a log. */
final class Speech {
    private static final AudioAttributes GUIDE = new AudioAttributes.Builder()
        .setUsage(AudioAttributes.USAGE_ASSISTANCE_NAVIGATION_GUIDANCE).setContentType(AudioAttributes.CONTENT_TYPE_SPEECH).build();
    /** The engine is asked again after this time, so that a newly installed voice is found. */
    private static final long STALE = 5_000;
    private static volatile Speech self;

    private static final class Phrase {
        final String id, text, voice;
        final double rate, volume;
        Phrase(String id, String text, String voice, double rate, double volume) { this.id = id; this.text = text; this.voice = voice == null ? "" : voice; this.rate = rate; this.volume = volume; }
    }

    private final Context app;
    private final AudioManager audio;
    private final HandlerThread thread = new HandlerThread("speech");
    private final Handler work;
    private final AudioFocusRequest focus;

    private volatile String list = "[]";
    private volatile boolean telugu, known;
    private volatile long listed;

    // Only on the own thread:
    private TextToSpeech tts;
    private boolean ready, focused, closed, again;
    private final Map<String, Voice> voices = new HashMap<>();
    private final List<Phrase> early = new ArrayList<>();
    private final Set<String> running = new LinkedHashSet<>();

    Speech(Context c) {
        app = c.getApplicationContext();
        audio = (AudioManager) app.getSystemService(Context.AUDIO_SERVICE);
        thread.start();
        work = new Handler(thread.getLooper());
        focus = new AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT_MAY_DUCK).setAudioAttributes(GUIDE)
            .setOnAudioFocusChangeListener(change -> {
                // A call or another speaker took over: quiet at once. A mere "please quieter" is no reason.
                if (change == AudioManager.AUDIOFOCUS_LOSS || change == AudioManager.AUDIOFOCUS_LOSS_TRANSIENT) stop();
            }, work).build();
        self = this;
        work.post(this::open);
    }

    // ---- from the bridge, any thread

    String voices() {
        long now = SystemClock.elapsedRealtime();
        if (known && now - listed > STALE) { listed = now; work.post(this::look); }
        return list;
    }
    /** Is there a Telugu voice on the phone itself? */
    boolean telugu() { return telugu; }
    void speak(String id, String text, String voice, double rate, double volume) { work.post(() -> say(new Phrase(id, text, voice, rate, volume))); }
    void hush() { work.post(this::stop); }
    void close() {
        if (self == this) self = null;
        work.post(() -> { closed = true; stop(); if (tts != null) tts.shutdown(); tts = null; thread.quitSafely(); });
    }

    // ---- on the own thread

    private void open() {
        if (closed) return;
        ready = false;
        TextToSpeech[] mine = new TextToSpeech[1];
        // The answer may come while the constructor still runs; behind it in the queue everything stands in its place.
        mine[0] = tts = new TextToSpeech(app, status -> work.post(() -> { if (tts == mine[0]) opened(status == TextToSpeech.SUCCESS); }));
    }
    private void opened(boolean good) {
        if (closed) return;
        ready = good;
        if (good) {
            tts.setAudioAttributes(GUIDE);
            tts.setOnUtteranceProgressListener(ear);
            look();
        } else {
            tts = null; // the next phrase tries again
            known = true;
            Bridge.tell("voices", "{}");
        }
        List<Phrase> waiting = new ArrayList<>(early);
        early.clear();
        for (Phrase p : waiting) if (good) say(p); else tell(p.id, "error");
    }

    private void look() {
        if (!ready || closed) return;
        Set<Voice> all = null;
        Voice usual = null;
        try { all = tts.getVoices(); usual = tts.getDefaultVoice(); } catch (RuntimeException e) { /* some makers' engines fail here */ }
        voices.clear();
        List<String> out = new ArrayList<>();
        boolean te = false;
        try {
            if (all != null) for (Voice v : all) {
                String lang = tag(v.getLocale());
                if (!lang.startsWith("te") && !lang.startsWith("en")) continue;
                Set<String> f = v.getFeatures();
                // Listed, but its data are not on the phone: it would stay silent.
                if (f != null && f.contains(TextToSpeech.Engine.KEY_FEATURE_NOT_INSTALLED)) continue;
                boolean local = !v.isNetworkConnectionRequired();
                voices.put(v.getName(), v);
                out.add(entry(v.getName(), v.getName(), lang, local, usual != null && v.getName().equals(usual.getName())));
                te |= local && lang.startsWith("te");
            }
            // Engines without a list still say which languages they have.
            if (all == null || all.isEmpty()) {
                if (has("te")) { te = true; out.add(entry("lang:te", "Telugu", "te-IN", true, false)); }
                if (has("en")) out.add(entry("lang:en", "English", "en-IN", true, true));
            }
        } catch (JSONException e) { return; }
        Collections.sort(out); // the engine gives them without order
        String now = "[" + String.join(",", out) + "]";
        boolean changed = !known || !now.equals(list);
        telugu = te;
        listed = SystemClock.elapsedRealtime();
        list = now;
        known = true;
        if (changed) Bridge.tell("voices", "{}");
    }
    private boolean has(String lang) {
        try { return tts.isLanguageAvailable(new Locale(lang, "IN")) >= TextToSpeech.LANG_AVAILABLE; } catch (RuntimeException e) { return false; }
    }
    private static String entry(String id, String name, String lang, boolean local, boolean usual) throws JSONException {
        return new JSONObject().put("id", id).put("name", name).put("lang", lang).put("local", local).put("default", usual).toString();
    }
    /** te-IN, also from engines that say tel-IND. */
    private static String tag(Locale l) {
        String lang = l.getLanguage(), land = l.getCountry();
        if (lang.equals("tel")) lang = "te";
        if (lang.equals("eng")) lang = "en";
        if (land.equals("IND")) land = "IN";
        if (land.equals("USA")) land = "US";
        if (land.equals("GBR")) land = "GB";
        return land.isEmpty() ? lang : lang + "-" + land;
    }

    private void say(Phrase p) {
        if (closed) { tell(p.id, "error"); return; }
        // Volume 0 is the page's way to wake up a browser. Nothing to hear, so nothing to disturb the music for.
        if (p.volume <= 0 || p.text.trim().isEmpty()) { tell(p.id, "start"); tell(p.id, "end"); return; }
        if (!ready) { early.add(p); if (tts == null) open(); return; }
        if (inCall()) { tell(p.id, "error"); return; }
        Voice v = voices.get(p.voice);
        try {
            // Never another language's voice for this text.
            boolean fits = v != null ? tts.setVoice(v) == TextToSpeech.SUCCESS
                : p.voice.startsWith("lang:") && tts.setLanguage(new Locale(p.voice.substring(5), "IN")) >= TextToSpeech.LANG_AVAILABLE;
            if (!fits) { broken(p); return; }
            tts.setSpeechRate((float) Math.max(0.3, Math.min(3, p.rate)));
            if (!focused) focused = audio.requestAudioFocus(focus) == AudioManager.AUDIOFOCUS_REQUEST_GRANTED;
            Bundle how = new Bundle();
            how.putFloat(TextToSpeech.Engine.KEY_PARAM_VOLUME, (float) Math.min(1, p.volume));
            running.add(p.id);
            if (tts.speak(p.text, TextToSpeech.QUEUE_ADD, how, p.id) != TextToSpeech.SUCCESS) { running.remove(p.id); broken(p); return; }
            // Some engines never report the end; the music must not stay low for ever.
            work.postDelayed(() -> over(p.id, "error"), 60_000 + p.text.length() * 250L);
        } catch (RuntimeException e) { running.remove(p.id); broken(p); }
    }

    /** The engine was updated or ended by the phone: opened anew once, then the phrase is said. */
    private void broken(Phrase p) {
        if (again) { again = false; tell(p.id, "error"); quiet(); return; }
        stop();
        again = true;
        try { if (tts != null) tts.shutdown(); } catch (RuntimeException e) { /* gone already */ }
        early.add(p);
        open();
    }

    private boolean inCall() {
        int m = audio.getMode();
        return m == AudioManager.MODE_IN_CALL || m == AudioManager.MODE_IN_COMMUNICATION || m == AudioManager.MODE_RINGTONE;
    }
    /** Everything said and waiting ends here, and each phrase is reported. */
    private void stop() {
        List<String> ids = new ArrayList<>(running);
        running.clear();
        if (tts != null && ready && !ids.isEmpty()) try { tts.stop(); } catch (RuntimeException e) { /* gone already */ }
        for (Phrase p : early) ids.add(p.id);
        early.clear();
        for (String id : ids) tell(id, "error");
        quiet();
    }
    private void quiet() {
        if (running.isEmpty() && focused) { audio.abandonAudioFocusRequest(focus); focused = false; }
    }
    private void over(String id, String what) {
        if (!running.remove(id)) return;
        if (what.equals("end")) again = false;
        tell(id, what);
        quiet();
    }
    private final UtteranceProgressListener ear = new UtteranceProgressListener() {
        @Override public void onStart(String id) { work.post(() -> { if (running.contains(id)) tell(id, "start"); }); }
        @Override public void onDone(String id) { work.post(() -> over(id, "end")); }
        @Override public void onError(String id) { work.post(() -> over(id, "error")); }
        @Override public void onError(String id, int code) { work.post(() -> over(id, "error")); }
        @Override public void onStop(String id, boolean interrupted) { work.post(() -> over(id, "error")); }
    };
    private static void tell(String id, String what) { Bridge.tell("spoken", "{\"id\":" + JSONObject.quote(id) + ",\"what\":\"" + what + "\"}"); }

    // ---- main thread

    /** A drive begins in Telugu and the phone has no Telugu voice: offered once, in Telugu. */
    static void offer(MainActivity a) {
        Speech s = self;
        if (s == null || !s.known || s.telugu || !"te".equals(a.lang()) || a.isFinishing()) return;
        SharedPreferences kept = a.getSharedPreferences("drive", Context.MODE_PRIVATE);
        if (kept.getBoolean("voice", false)) return;
        kept.edit().putBoolean("voice", true).apply();
        new AlertDialog.Builder(a)
            .setTitle(DriveService.text(a, R.string.drive_voice_title))
            .setMessage(DriveService.text(a, R.string.drive_voice_text))
            .setNegativeButton(DriveService.text(a, R.string.drive_not_now), null)
            .setPositiveButton(DriveService.text(a, R.string.drive_voice_get), (d, w) -> {
                if (!DriveService.open(a, new Intent(TextToSpeech.Engine.ACTION_INSTALL_TTS_DATA))) DriveService.open(a, new Intent("com.android.settings.TTS_SETTINGS"));
            }).show();
    }
}
