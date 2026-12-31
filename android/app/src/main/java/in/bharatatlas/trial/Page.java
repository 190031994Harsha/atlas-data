package in.bharatatlas.trial;

import android.annotation.SuppressLint;
import android.content.Context;
import android.content.MutableContextWrapper;
import android.content.res.Configuration;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.SystemClock;
import android.view.ViewGroup;
import android.webkit.ConsoleMessage;
import android.webkit.GeolocationPermissions;
import android.webkit.PermissionRequest;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.ServiceWorkerClient;
import android.webkit.ServiceWorkerController;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.webkit.WebViewRenderProcess;

import java.io.ByteArrayInputStream;
import java.util.HashMap;
import java.util.Locale;

/**
 * The one WebView with the site. It belongs to the process, not to the window: during a drive it lives on when the window is closed, and a new window takes it over.
 * Everything here runs on the main thread, except what the WebView asks on its own threads (intercept).
 */
@SuppressLint("ViewConstructor")
final class Page extends WebView {
    /** Null while there is none. */
    static Page now;
    /** Wishes of the page and of DriveService; they outlive one WebView. */
    static boolean trip, closable, awake;
    static volatile boolean front;

    private static volatile String lang;
    private static long[] deaths = {0, 0, 0}; // times of the last three
    private static boolean wished; // the next death of the renderer is our own doing

    private final Site site;
    private String rest = "";
    private boolean asleep;
    private int shown = VISIBLE;
    /** The last loading of a whole page failed: our note covers it. */
    boolean failed;

    static Page open(Context c, String rest) {
        Page p = new Page(new MutableContextWrapper(c));
        now = p;
        p.go(rest);
        p.power();
        return p;
    }

    @SuppressLint({"SetJavaScriptEnabled", "JavascriptInterface"})
    private Page(MutableContextWrapper c) {
        super(c);
        site = Site.of(c);
        WebView.setWebContentsDebuggingEnabled(BuildConfig.PROBE);
        setBackgroundColor(Color.rgb(6, 12, 23));
        setOverScrollMode(OVER_SCROLL_NEVER);
        WebSettings s = getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false); // chosen files come through the file choice all the same
        s.setSafeBrowsingEnabled(false);
        s.setGeolocationEnabled(false); // web/position.ts answers instead
        s.setSupportMultipleWindows(false); // links with target=_blank then come to shouldOverrideUrlLoading
        s.setJavaScriptCanOpenWindowsAutomatically(false);
        s.setUseWideViewPort(true);
        s.setSupportZoom(false);
        ServiceWorkerController worker = ServiceWorkerController.getInstance();
        worker.getServiceWorkerWebSettings().setBlockNetworkLoads(true);
        worker.setServiceWorkerClient(new ServiceWorkerClient() {
            // A service worker would go around Site and Packs. android.js takes the door away, this is the lock.
            @Override public WebResourceResponse shouldInterceptRequest(WebResourceRequest q) {
                return new WebResourceResponse("text/plain", "utf-8", 404, "Not Found", new HashMap<>(), new ByteArrayInputStream(new byte[0]));
            }
        });
        addJavascriptInterface(new Bridge(c), "AtlasNative");
        setWebViewClient(new Client());
        setWebChromeClient(new Chrome());
        setDownloadListener((url, agent, disposition, mime, length) -> {
            if (url.startsWith("https:") && Bridge.activity() != null) Bridge.activity().outside(Uri.parse(url));
        });
    }

    void go(String to) {
        failed = false;
        rest = to;
        loadUrl(site.address(to));
    }
    /** The present address after that of the site, for a new page after this one. */
    String rest() {
        String here = getUrl();
        return failed || here == null ? rest : site.rest(here);
    }
    boolean atHome() { return rest().isEmpty() || rest().startsWith("#") || rest().startsWith("?") || rest().startsWith("index.html"); }

    // ---- window, sleep, drive ----
    void attach(MainActivity a, ViewGroup to) {
        detach();
        ((MutableContextWrapper) getContext()).setBaseContext(a);
        to.addView(this, new ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        requestFocus(); // otherwise the first key after a new start is lost
    }
    void detach() {
        if (getParent() instanceof ViewGroup) ((ViewGroup) getParent()).removeView(this);
        ((MutableContextWrapper) getContext()).setBaseContext(getContext().getApplicationContext());
    }
    void close() {
        if (now == this) now = null;
        if (asleep) resumeTimers(); // it holds for all WebViews of the process
        detach();
        destroy();
    }

    /** Asleep behind another app or with the screen off, except during a drive. */
    void power() {
        setRendererPriorityPolicy(RENDERER_PRIORITY_IMPORTANT, !trip);
        boolean sleep = !front && !trip;
        if (sleep != asleep) {
            asleep = sleep;
            if (sleep) { onPause(); pauseTimers(); } else { resumeTimers(); onResume(); }
        }
        super.onWindowVisibilityChanged(trip ? VISIBLE : shown);
    }
    @Override protected void onWindowVisibilityChanged(int visibility) {
        shown = visibility;
        super.onWindowVisibilityChanged(trip ? VISIBLE : visibility);
    }

    /** A new document has begun: nothing is open, nothing is wished. A drive stays; web/trip.ts takes it up again. */
    static void fresh() {
        closable = awake = false;
        if (Bridge.activity() != null) { Bridge.activity().awake(); Bridge.activity().backState(); }
        Bridge.tell("hidden", "{\"hidden\":" + !front + "}");
    }

    /** The watchdog heard nothing for a minute. A hanging script cannot be reloaded, so its process is ended; the page is then built anew. */
    static void again() {
        if (now == null) return;
        WebViewRenderProcess p = Build.VERSION.SDK_INT >= 29 ? now.getWebViewRenderProcess() : null;
        if (p == null || Build.VERSION.SDK_INT < 29) { now.reload(); return; }
        wished = true;
        if (!p.terminate()) { wished = false; now.reload(); }
    }

    // ---- language ----
    static String lang(Context c) {
        String l = lang;
        if (l == null) l = lang = c.getSharedPreferences("atlas", Context.MODE_PRIVATE).getString("lang", Locale.getDefault().getLanguage().equals("te") ? "te" : "en");
        return l;
    }
    static void lang(Context c, String l) {
        if (l.equals(lang)) return;
        lang = l;
        c.getSharedPreferences("atlas", Context.MODE_PRIVATE).edit().putString("lang", l).apply();
    }
    static String text(Context c, int id) { return text(c, id, lang(c)); }
    static String text(Context c, int id, String lang) {
        Configuration f = new Configuration(c.getResources().getConfiguration());
        f.setLocale(new Locale(lang));
        return c.createConfigurationContext(f).getString(id);
    }

    // ---- what the WebView asks ----
    private final class Client extends WebViewClient {
        @Override public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest q) { return site.intercept(q); }

        @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest q) {
            Uri u = q.getUrl();
            if (site.mine(u) && !(q.isForMainFrame() && site.file(u))) {
                if (q.isForMainFrame()) { failed = false; rest = site.rest(u.toString()); }
                return false;
            }
            if (q.isForMainFrame() && Bridge.activity() != null) Bridge.activity().outside(u);
            return true;
        }
        @Override public void onPageStarted(WebView v, String url, Bitmap icon) {
            if (v == now) fresh();
        }
        @Override public void onPageCommitVisible(WebView v, String url) {
            MainActivity.probe("page");
            if (!failed && Bridge.activity() != null) Bridge.activity().uncover();
        }
        @Override public void doUpdateVisitedHistory(WebView v, String url, boolean reload) {
            if (!failed) rest = site.rest(url);
            if (Bridge.activity() != null) Bridge.activity().backState();
        }
        @Override public void onReceivedError(WebView v, WebResourceRequest q, WebResourceError e) {
            int code = e.getErrorCode();
            boolean net = code == ERROR_HOST_LOOKUP || code == ERROR_CONNECT || code == ERROR_TIMEOUT || code == ERROR_IO;
            if (net && "https".equals(q.getUrl().getScheme()) && Bridge.packs(getContext()).has(q.getUrl().toString())) Bridge.packs(getContext()).failed();
            if (!q.isForMainFrame()) return;
            failed = true;
            if (Bridge.activity() != null) Bridge.activity().noPage();
        }
        @Override public boolean onRenderProcessGone(WebView v, RenderProcessGoneDetail d) {
            Page dead = (Page) v;
            String to = dead.rest;
            MainActivity.probe("renderer gone, crash " + d.didCrash());
            boolean ours = wished, current = now == dead;
            wished = false;
            dead.close();
            if (!current) return true;
            MainActivity a = Bridge.activity();
            int often = ours || !d.didCrash() ? 1 : died();
            if (often == 2) to = weaker(to);
            if (often >= 3) { // also during a drive: a page that dies again and again guides nobody
                if (trip) DriveService.set(v.getContext().getApplicationContext(), false);
                if (a != null) a.broken(to);
                return true;
            }
            if (a != null) a.rebuild(to); else if (trip) open(v.getContext().getApplicationContext(), to);
            return true;
        }
    }
    /** How many times in the last two minutes. */
    private static int died() {
        long t = SystemClock.elapsedRealtime();
        deaths = new long[] {deaths[1], deaths[2], t};
        int n = 0;
        for (long d : deaths) if (d > 0 && t - d < 120_000) n++;
        return n;
    }
    /** After the second death within two minutes: the simple drawing. */
    private static String weaker(String rest) { return rest.isEmpty() || rest.startsWith("#") ? "?q=0" + rest : rest; }

    private static final class Chrome extends WebChromeClient {
        /** Always true: otherwise the WebView writes the line with its address into the log of the phone. */
        @Override public boolean onConsoleMessage(ConsoleMessage m) { return true; }
        @Override public void onGeolocationPermissionsShowPrompt(String origin, GeolocationPermissions.Callback c) { c.invoke(origin, false, false); }
        @Override public void onPermissionRequest(PermissionRequest q) {
            MainActivity a = Bridge.activity();
            if (a == null || !Site.of(a).mine(Uri.parse(q.getOrigin() + "").buildUpon().path(Site.of(a).path()).build())) { q.deny(); return; }
            a.media(q);
        }
        @Override public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> then, FileChooserParams p) {
            MainActivity a = Bridge.activity();
            if (a == null) return false;
            a.choose(then, p);
            return true;
        }
    }
}
