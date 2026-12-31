package in.bharatatlas.trial;

import android.content.Context;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.webkit.JavascriptInterface;

import org.json.JSONException;
import org.json.JSONObject;

import java.util.Locale;

/** The object `AtlasNative` of the page. Only hands on; which page may see it is watched over by Page and Site. The page calls on a thread of the WebView. */
final class Bridge {
    static final Handler MAIN = new Handler(Looper.getMainLooper());
    /** Set on the main thread, read from everywhere. */
    static volatile MainActivity open;

    private static Speech speech;
    private static Packs packs;
    private final Context app;

    Bridge(Context c) { app = c.getApplicationContext(); }

    /** The window of the app, null if it is closed. */
    static MainActivity activity() { return open; }

    /** An event for the page, from any thread; dropped if no page is there. */
    static void tell(String type, String json) {
        MAIN.post(() -> { if (Page.now != null) Page.now.evaluateJavascript("window.atlasPhone&&atlasPhone.on(" + JSONObject.quote(type) + "," + json + ")", null); });
    }

    static synchronized Speech speech(Context c) {
        if (speech == null) speech = new Speech(c.getApplicationContext());
        return speech;
    }
    static synchronized Packs packs(Context c) {
        if (packs == null) packs = new Packs(c.getApplicationContext());
        return packs;
    }
    /** The app is closed: the voice program of the phone is let go. */
    static synchronized void quiet() {
        if (speech != null) speech.close();
        speech = null;
    }

    @JavascriptInterface public String info() {
        try {
            return new JSONObject()
                .put("version", BuildConfig.VERSION_NAME)
                .put("sdk", Build.VERSION.SDK_INT)
                .put("telugu", Locale.getDefault().getLanguage().equals("te"))
                .put("ear", Ear.there(app))
                .put("probe", BuildConfig.PROBE)
                .put("trip", DriveService.running())
                .put("asked", Site.asked.get()).put("outside", Site.outside.get())
                .toString();
        } catch (JSONException e) { return "{}"; }
    }
    @JavascriptInterface public void page(String lang, boolean closable) {
        MAIN.post(() -> {
            Page.lang(app, "te".equals(lang) ? "te" : "en");
            Page.closable = closable;
            MainActivity a = open;
            if (a != null) a.backState();
        });
    }

    @JavascriptInterface public void watch(boolean high) { Position.watch(app, high); }
    @JavascriptInterface public void unwatch() { Position.unwatch(app); }
    @JavascriptInterface public String where() { return Position.where(); }
    @JavascriptInterface public void trip(boolean on) { DriveService.set(app, on); }
    @JavascriptInterface public void beat() { DriveService.beat(); }
    @JavascriptInterface public void notice(String title, String text) { DriveService.notice(title, text); }

    @JavascriptInterface public String voices() { return speech(app).voices(); }
    @JavascriptInterface public void speak(String id, String text, String voice, double rate, double volume) { speech(app).speak(id, text, voice, rate, volume); }
    @JavascriptInterface public void hush() { speech(app).hush(); }
    @JavascriptInterface public void listen(String lang) { MAIN.post(() -> Ear.listen(lang)); }
    @JavascriptInterface public void listenStop() { MAIN.post(Ear::stop); }

    @JavascriptInterface public void awake(boolean on) {
        MAIN.post(() -> { Page.awake = on; if (open != null) open.awake(); });
    }
    @JavascriptInterface public void share(String title, String text, String url, String name, String mime, String base64) { Files.share(app, title, text, url, name, mime, base64); }
    @JavascriptInterface public void save(String name, String mime, String base64) { Files.save(app, name, mime, base64); }

    @JavascriptInterface public void print(String html, String name) { MAIN.post(() -> Paper.print(html, name)); }

    @JavascriptInterface public String packs() { return packs(app).list(); }
    @JavascriptInterface public void packStart(String json) { packs(app).start(json); }
    @JavascriptInterface public void packStop(String id) { packs(app).stop(id); }
    @JavascriptInterface public void packDrop(String id) { packs(app).drop(id); }
    @JavascriptInterface public void packCatalog(String json) { packs(app).catalog(json); }
    @JavascriptInterface public String room() { return packs(app).room(); }
}
