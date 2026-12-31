package in.bharatatlas.trial;

import android.annotation.SuppressLint;
import android.content.Context;
import android.print.PrintAttributes;
import android.print.PrintManager;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebView;
import android.webkit.WebViewClient;

/** The print window of the phone (paper or PDF): a WebView has none of its own. Main thread. */
final class Paper {
    /** The sheet that is being printed; without a reference it would be thrown away in the middle. */
    @SuppressLint("StaticFieldLeak") private static WebView sheet;

    private Paper() {}

    /** `html`: a sheet inside the page (school sheets); empty: the page itself. A sheet runs no script and does not know AtlasNative. */
    static void print(String html, String name) {
        MainActivity a = Bridge.activity();
        if (a == null || Page.now == null) return;
        if (html.isEmpty()) { hand(a, Page.now, name); return; }
        Site site = Site.of(a);
        WebView w = new WebView(a);
        w.getSettings().setAllowFileAccess(false);
        w.getSettings().setAllowContentAccess(false);
        w.setWebViewClient(new WebViewClient() {
            private boolean done;
            @Override public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest q) { return site.intercept(q); }
            @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest q) { return true; }
            @Override public void onPageFinished(WebView v, String url) {
                if (done) return;
                done = true;
                if (Bridge.activity() == a && !a.isFinishing()) hand(a, v, name);
            }
        });
        if (sheet != null) sheet.destroy();
        sheet = w;
        w.loadDataWithBaseURL(site.address(""), html, "text/html", "utf-8", null);
    }

    private static void hand(MainActivity a, WebView w, String name) {
        PrintManager m = (PrintManager) a.getSystemService(Context.PRINT_SERVICE);
        String title = name.isEmpty() ? "Bharat Atlas" : name;
        if (m == null) return;
        try {
            m.print(title, w.createPrintDocumentAdapter(title), new PrintAttributes.Builder().setMediaSize(PrintAttributes.MediaSize.ISO_A4).build());
            MainActivity.probe("print");
        } catch (RuntimeException e) { /* no print service on this phone */ }
    }
}
