package in.bharatatlas.trial;
public final class MainActivity extends android.app.Activity {
  @Override protected void onCreate(android.os.Bundle b) { super.onCreate(b); var w = new android.webkit.WebView(this); android.webkit.WebView.setWebContentsDebuggingEnabled(true); w.getSettings().setJavaScriptEnabled(true); w.loadUrl("file:///android_asset/site/index.html"); setContentView(w); }
}
