package in.bharatatlas.trial;

import android.Manifest;
import android.content.Context;
import android.content.Intent;
import android.os.Bundle;
import android.speech.RecognitionListener;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;

import org.json.JSONObject;

import java.util.ArrayList;

/** The speech recogniser of the phone for one question. The page knows it as `webkitSpeechRecognition` (web/ear.ts). Main thread only. */
final class Ear {
    private static SpeechRecognizer recogniser;
    /** Which question is being heard; words that come late for an older one are dropped. */
    private static int turn;

    private Ear() {}

    static boolean there(Context c) { return SpeechRecognizer.isRecognitionAvailable(c); }

    static void listen(String lang) {
        close();
        final int mine = ++turn;
        MainActivity a = Bridge.activity();
        if (a == null) { fail("service-not-allowed"); return; }
        if (!there(a)) { fail("language-not-supported"); return; }
        a.ask(new String[] {Manifest.permission.RECORD_AUDIO}, R.string.why_microphone, yes -> {
            if (mine != turn) return;
            if (yes && Bridge.activity() != null) begin(lang, mine); else fail("not-allowed");
        });
    }

    private static void begin(String lang, int mine) {
        try {
            recogniser = SpeechRecognizer.createSpeechRecognizer(Bridge.activity());
            recogniser.setRecognitionListener(new Listener(mine));
            recogniser.startListening(new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH)
                .putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                .putExtra(RecognizerIntent.EXTRA_LANGUAGE, "te-IN".equals(lang) ? "te-IN" : "en-IN")
                .putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true)
                .putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1));
        } catch (RuntimeException e) { // some phones name a recogniser that cannot be started
            close();
            fail("service-not-allowed");
        }
    }

    /** No more sound; what was heard so far still becomes an answer. */
    static void stop() {
        if (recogniser != null) recogniser.stopListening(); else turn++;
    }

    static void close() {
        turn++;
        if (recogniser != null) recogniser.destroy();
        recogniser = null;
    }

    /** The app goes behind: nobody listens there, and the page is told so. */
    static void leave() {
        if (recogniser == null) return;
        close();
        fail("no-speech");
    }

    private static void fail(String why) { say("", true, why); }
    private static void say(String text, boolean last, String error) {
        Bridge.tell("heard", "{\"text\":" + JSONObject.quote(text) + ",\"final\":" + last + ",\"error\":" + (error == null ? "null" : JSONObject.quote(error)) + "}");
    }

    private static String why(int code) {
        switch (code) {
            case SpeechRecognizer.ERROR_AUDIO: return "audio-capture";
            case SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS: return "not-allowed";
            case SpeechRecognizer.ERROR_NO_MATCH: case SpeechRecognizer.ERROR_SPEECH_TIMEOUT: return "no-speech";
            case 12: case 13: return "language-not-supported"; // ERROR_LANGUAGE_NOT_SUPPORTED, ERROR_LANGUAGE_UNAVAILABLE, named since Android 12
            default: return "network"; // no net, a busy server or recogniser: the page then offers to try again or to type
        }
    }

    private static final class Listener implements RecognitionListener {
        private final int mine;
        Listener(int turn) { mine = turn; }
        private String words(Bundle b) {
            ArrayList<String> all = b == null ? null : b.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
            return all == null || all.isEmpty() || all.get(0) == null ? "" : all.get(0);
        }
        @Override public void onPartialResults(Bundle b) { if (mine == turn && !words(b).isEmpty()) say(words(b), false, null); }
        @Override public void onResults(Bundle b) {
            if (mine != turn) return;
            String text = words(b);
            close();
            say(text, true, text.isEmpty() ? "no-speech" : null);
        }
        @Override public void onError(int code) {
            if (mine != turn) return;
            close();
            fail(why(code));
        }
        @Override public void onReadyForSpeech(Bundle b) {}
        @Override public void onBeginningOfSpeech() {}
        @Override public void onRmsChanged(float db) {}
        @Override public void onBufferReceived(byte[] b) {}
        @Override public void onEndOfSpeech() {}
        @Override public void onEvent(int type, Bundle b) {}
    }
}
