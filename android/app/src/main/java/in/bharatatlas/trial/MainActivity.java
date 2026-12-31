package in.bharatatlas.trial;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.ClipData;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.SystemClock;
import android.provider.MediaStore;
import android.provider.Settings;
import android.util.Log;
import android.view.View;
import android.view.Window;
import android.view.WindowInsets;
import android.view.WindowManager;
import android.webkit.PermissionRequest;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.TextView;
import android.widget.Toast;
import android.window.OnBackInvokedCallback;
import android.window.OnBackInvokedDispatcher;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** The window: the page or one of our own notes over it, the back button, permissions with their reason, choice of files, links that lead out. */
public final class MainActivity extends Activity {
    /** signal.throwIfAborted and all else that the site needs. */
    private static final int OLDEST_CHROME = 100;
    private static final int ASK = 7, CHOOSE = 8;
    private static final long ANSWER = 700;

    private FrameLayout place;
    private View cover;
    private TextView say;
    private Button act;
    private View busy;

    private String rest = ""; // what to show, without our address
    private Runnable retry;
    private int tries;
    private ConnectivityManager.NetworkCallback net;
    private boolean online;
    private OnBackInvokedCallback back;
    private boolean backHeld;

    // ---- life ----
    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        Bridge.open = this;
        setContentView(R.layout.main);
        place = findViewById(R.id.place);
        cover = findViewById(R.id.cover);
        say = findViewById(R.id.say);
        act = findViewById(R.id.act);
        busy = findViewById(R.id.busy);
        edges();
        new Thread(() -> Files.tidy(getApplicationContext()), "tidy").start();
        if (saved != null) rest = saved.getString("rest", "");
        if (tooOld()) {
            note(R.string.too_old, R.string.update, () -> outside(Uri.parse("market://details?id=" + maker())));
            return;
        }
        watchNet();
        if (Page.now != null) { // a drive went on without a window
            Page.now.attach(this, place);
            if (!Page.now.failed) uncover();
            awake();
            return;
        }
        begin();
    }
    @Override protected void onStart() {
        super.onStart();
        Page.front = true;
        if (Page.now != null) Page.now.power();
        else if (retry == null && place.getChildCount() == 0 && Site.of(this).known() && !tooOld()) begin(); // its process died while nobody looked
        Bridge.tell("hidden", "{\"hidden\":false}");
    }
    @Override protected void onStop() {
        super.onStop();
        Page.front = false;
        Bridge.tell("hidden", "{\"hidden\":true}");
        Ear.leave();
        if (Page.now != null) Bridge.MAIN.post(() -> { if (Page.now != null) Page.now.power(); });
    }
    @Override protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        out.putString("rest", Page.now == null ? rest : Page.now.rest());
    }
    @Override protected void onDestroy() {
        super.onDestroy();
        holdBack(false);
        if (net != null) getSystemService(ConnectivityManager.class).unregisterNetworkCallback(net);
        net = null;
        retry = null;
        Bridge.MAIN.removeCallbacks(lookup);
        if (chosen != null) chosen.onReceiveValue(null);
        chosen = null;
        Ear.close();
        if (Bridge.open == this) {
            Bridge.open = null;
            if (Page.now != null) { if (Page.trip) Page.now.detach(); else Page.now.close(); }
            if (!Page.trip) Bridge.quiet();
        }
        for (Wish w; (w = wishes.poll()) != null; ) w.then.done(false);
    }

    /** During a drive the page goes on without being seen. Also called when no window is there; a second call with the same value does nothing. */
    static void trip(boolean on) {
        Bridge.MAIN.post(() -> {
            if (Page.trip == on) return;
            Page.trip = on;
            if (Page.now == null) return;
            if (!on && Bridge.open == null) { Page.now.close(); Bridge.quiet(); } else Page.now.power();
        });
    }
    /** For the watchdog of DriveService: the same address once more. */
    static void reload() { Bridge.MAIN.post(Page::again); }
    /** The language of the page. */
    String lang() { return Page.lang(this); }
    /** Signs for the tests, only in the test build, never with an address, a position or a name. */
    static void probe(String what) { if (BuildConfig.PROBE) Log.i("Atlas", "Atlas: test " + what); }

    void awake() {
        if (Page.awake) getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        else getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
    }

    // ---- the page and our notes ----
    private final Runnable lookup = this::begin;

    private void begin() {
        Bridge.MAIN.removeCallbacks(lookup);
        Site site = Site.of(this);
        if (site.known()) { show(rest); return; }
        busy.setVisibility(View.VISIBLE);
        site.find(a -> {
            if (Bridge.open != this) return;
            busy.setVisibility(View.GONE);
            if (a == Site.Answer.FOUND) { show(rest); return; }
            note(a == Site.Answer.NO_NET ? R.string.no_net : R.string.later, R.string.again, this::begin);
            // 5, 10, 20 ... 300 seconds; sooner when the net comes back or somebody presses
            Bridge.MAIN.postDelayed(lookup, Math.min(300_000L, 5_000L << Math.min(tries++, 6)));
        });
    }
    private void show(String to) {
        rest = to;
        retry = null;
        if (Page.now != null) Page.now.close();
        try { Page.open(this, to).attach(this, place); }
        catch (RuntimeException e) { note(R.string.too_old, R.string.update, () -> outside(Uri.parse("market://details?id=" + maker()))); } // the WebView is being updated in this moment, or is broken
    }
    /** The renderer has died. While nobody looks nothing is built, that would only cost memory. */
    void rebuild(String to) {
        rest = to;
        if (Page.front || Page.trip) show(to);
    }
    void broken(String to) {
        rest = to;
        note(R.string.broken, R.string.again, () -> show(to));
    }
    /** A page that is not in the package could not be loaded. */
    void noPage() { note(R.string.no_page, R.string.again, () -> { if (Page.now != null) Page.now.go(Page.now.rest()); }); }

    private void note(int text, int button, Runnable then) {
        // Before the page has said its language both are shown, that of the phone first.
        String first = lang(), other = first.equals("te") ? "en" : "te";
        say.setText(Page.text(this, text, first) + "\n\n" + Page.text(this, text, other));
        act.setText(Page.text(this, button, first) + "  ·  " + Page.text(this, button, other));
        act.setOnClickListener(v -> then.run());
        say.setVisibility(View.VISIBLE);
        act.setVisibility(View.VISIBLE);
        cover.setVisibility(View.VISIBLE);
        retry = text == R.string.too_old || text == R.string.broken ? () -> {} : then;
        backState();
        probe("note");
    }
    void uncover() {
        retry = null;
        tries = 0;
        cover.setVisibility(View.GONE);
        say.setVisibility(View.GONE);
        act.setVisibility(View.GONE);
        backState();
    }

    private void watchNet() {
        net = new ConnectivityManager.NetworkCallback() {
            @Override public void onAvailable(Network n) { Bridge.MAIN.post(() -> net(true)); }
            @Override public void onCapabilitiesChanged(Network n, NetworkCapabilities c) {
                if (c.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED)) Bridge.packs(getApplicationContext()).worked();
            }
            @Override public void onLost(Network n) { Bridge.MAIN.post(() -> net(false)); }
        };
        getSystemService(ConnectivityManager.class).registerDefaultNetworkCallback(net);
    }
    private void net(boolean there) {
        if (Bridge.open != this) return;
        boolean came = there && !online;
        if (there != online) Bridge.tell("net", "{\"online\":" + there + "}");
        online = there;
        if (came && retry != null) retry.run();
    }

    private boolean tooOld() {
        try {
            Matcher m = Pattern.compile("Chrome/(\\d+)").matcher(WebSettings.getDefaultUserAgent(this));
            return m.find() && Integer.parseInt(m.group(1)) < OLDEST_CHROME;
        } catch (RuntimeException e) { return true; } // no WebView at all
    }
    private static String maker() {
        android.content.pm.PackageInfo p = android.webkit.WebView.getCurrentWebViewPackage();
        return p == null || p.packageName.equals("com.android.webview") ? "com.google.android.webview" : p.packageName;
    }

    /** From Android 11 the window reaches under the bars, the cut-out and the keyboard; the page gets what is free. Before that the system does it. */
    private void edges() {
        Window w = getWindow();
        if (Build.VERSION.SDK_INT < 30) return;
        w.setDecorFitsSystemWindows(false);
        w.setNavigationBarContrastEnforced(false);
        WindowManager.LayoutParams p = w.getAttributes();
        p.layoutInDisplayCutoutMode = WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_ALWAYS;
        w.setAttributes(p);
        findViewById(R.id.root).setOnApplyWindowInsetsListener((v, all) -> {
            android.graphics.Insets i = all.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
            v.setPadding(i.left, i.top, i.right, i.bottom);
            return WindowInsets.CONSUMED;
        });
    }

    // ---- back ----
    /** From Android 13 the system shows where "back" leads, so it has to know beforehand whether we need the press ourselves. */
    void backState() {
        holdBack(Page.closable || Page.now != null && (Page.now.canGoBack() || !Page.now.atHome()) || Page.trip);
    }
    private void holdBack(boolean hold) {
        if (Build.VERSION.SDK_INT < 33 || hold == backHeld) return;
        backHeld = hold;
        if (back == null) back = this::goBack;
        if (hold) getOnBackInvokedDispatcher().registerOnBackInvokedCallback(OnBackInvokedDispatcher.PRIORITY_DEFAULT, back);
        else getOnBackInvokedDispatcher().unregisterOnBackInvokedCallback(back);
    }
    @SuppressWarnings("deprecation")
    @Override public void onBackPressed() { goBack(); }

    /** First the page closes what is open, then the way back, then the app is left. */
    private void goBack() {
        Page p = Page.now;
        if (p == null || retry != null || !Page.closable) { further(); return; }
        boolean[] answered = {false};
        Runnable late = () -> { if (!answered[0]) { answered[0] = true; further(); } }; // the page hangs
        p.evaluateJavascript("!!(window.atlasPhone&&atlasPhone.back())", yes -> {
            if (answered[0]) return;
            answered[0] = true;
            Bridge.MAIN.removeCallbacks(late);
            if (!"true".equals(yes)) further();
        });
        Bridge.MAIN.postDelayed(late, ANSWER);
    }
    private void further() {
        Page p = Page.now;
        if (p != null && p.canGoBack()) {
            p.failed = false;
            if (retry != null) uncover();
            p.goBack();
        } else if (p != null && !p.atHome()) {
            if (retry != null) uncover();
            p.go("");
        } else moveTaskToBack(true); // the page stays warm for the next look
    }

    // ---- links that lead out ----
    void outside(Uri u) {
        String s = u.getScheme() == null ? "" : u.getScheme();
        if (!Arrays.asList("https", "http", "tel", "mailto", "sms", "smsto", "geo", "whatsapp", "market").contains(s)) return;
        probe("outside " + s);
        start(new Intent(Intent.ACTION_VIEW, u).addCategory(s.startsWith("http") ? Intent.CATEGORY_BROWSABLE : Intent.CATEGORY_DEFAULT).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
    }
    void start(Intent i) {
        try { startActivity(i); }
        catch (ActivityNotFoundException | SecurityException e) { Toast.makeText(this, Page.text(this, R.string.no_app), Toast.LENGTH_LONG).show(); }
    }

    // ---- permissions: one at a time, each with its reason first ----
    private static final class Wish {
        final String[] permissions; final int reason; final Granted then;
        Wish(String[] p, int r, Granted t) { permissions = p; reason = r; then = t; }
    }
    private final ArrayDeque<Wish> wishes = new ArrayDeque<>();
    private boolean asking;
    private long asked;

    /** Main thread. `yes` if all are there; of exact and rough position one is enough. */
    void ask(String[] permissions, int reason, Granted then) {
        wishes.add(new Wish(permissions, reason, then));
        next();
    }
    private void next() {
        if (asking) return;
        Wish w = wishes.peek();
        if (w == null) return;
        if (missing(w).length == 0) { answer(true); return; }
        if (isFinishing() || isDestroyed()) { answer(false); return; }
        asking = true;
        new AlertDialog.Builder(this)
            .setMessage(Page.text(this, w.reason))
            .setPositiveButton(Page.text(this, R.string.allow), (d, i) -> { asked = SystemClock.elapsedRealtime(); requestPermissions(missing(w), ASK); })
            .setNegativeButton(Page.text(this, R.string.not_now), (d, i) -> answer(false))
            .setOnCancelListener(d -> answer(false))
            .show();
    }
    private void answer(boolean yes) {
        asking = false;
        Wish w = wishes.poll();
        if (w != null) w.then.done(yes);
        next();
    }
    private String[] missing(Wish w) {
        List<String> out = new ArrayList<>();
        for (String p : w.permissions) {
            if (Build.VERSION.SDK_INT < 33 && p.equals("android.permission.POST_NOTIFICATIONS")) continue; // nobody is asked there
            if (checkSelfPermission(p) != PackageManager.PERMISSION_GRANTED) out.add(p);
        }
        return out.toArray(new String[0]);
    }
    private boolean enough(Wish w) {
        List<String> m = Arrays.asList(missing(w));
        return m.isEmpty() || m.size() < w.permissions.length && m.size() == 1 && m.get(0).equals(Manifest.permission.ACCESS_FINE_LOCATION);
    }
    @Override public void onRequestPermissionsResult(int code, String[] permissions, int[] results) {
        super.onRequestPermissionsResult(code, permissions, results);
        Wish w = wishes.peek();
        if (code != ASK || w == null) return;
        if (enough(w)) { answer(true); return; }
        // Refused twice: the system answers at once and shows nothing. Then only the settings help.
        if (SystemClock.elapsedRealtime() - asked > 400 || isFinishing()) { answer(false); return; }
        new AlertDialog.Builder(this)
            .setMessage(Page.text(this, R.string.blocked))
            .setPositiveButton(Page.text(this, R.string.open_settings), (d, i) -> { start(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", getPackageName(), null))); answer(false); })
            .setNegativeButton(Page.text(this, R.string.not_now), (d, i) -> answer(false))
            .setOnCancelListener(d -> answer(false))
            .show();
    }

    /** Camera and microphone for the page itself. */
    void media(PermissionRequest q) {
        List<String> need = new ArrayList<>(), give = new ArrayList<>();
        for (String r : q.getResources()) {
            if (r.equals(PermissionRequest.RESOURCE_VIDEO_CAPTURE)) { need.add(Manifest.permission.CAMERA); give.add(r); }
            if (r.equals(PermissionRequest.RESOURCE_AUDIO_CAPTURE)) { need.add(Manifest.permission.RECORD_AUDIO); give.add(r); }
        }
        if (give.isEmpty()) { q.deny(); return; }
        ask(need.toArray(new String[0]), need.contains(Manifest.permission.CAMERA) ? R.string.why_camera : R.string.why_microphone, yes -> {
            try { if (yes) q.grant(give.toArray(new String[0])); else q.deny(); }
            catch (IllegalStateException e) { /* the page has gone on meanwhile */ }
        });
    }

    // ---- choice of files ----
    private ValueCallback<Uri[]> chosen;
    private Uri photo;

    void choose(ValueCallback<Uri[]> then, WebChromeClient.FileChooserParams p) {
        if (chosen != null) chosen.onReceiveValue(null);
        chosen = then;
        boolean picture = String.join(",", p.getAcceptTypes()).contains("image");
        // For a picture the camera is offered too, as in the browser. Asked once with the reason; whoever refuses still has the gallery.
        Context c = getApplicationContext();
        boolean before = c.getSharedPreferences("atlas", MODE_PRIVATE).getBoolean("camera", false);
        boolean can = checkSelfPermission(Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED;
        if (!picture || can || before || !getPackageManager().hasSystemFeature(PackageManager.FEATURE_CAMERA_ANY)) { choose(p, picture && can); return; }
        c.getSharedPreferences("atlas", MODE_PRIVATE).edit().putBoolean("camera", true).apply();
        ask(new String[] {Manifest.permission.CAMERA}, R.string.why_camera, yes -> { if (chosen == then) choose(p, yes); });
    }
    private void choose(WebChromeClient.FileChooserParams p, boolean camera) {
        photo = null;
        Intent i = Intent.createChooser(p.createIntent(), null);
        if (camera) {
            photo = Files.photo(this);
            int lend = Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION;
            Intent take = new Intent(MediaStore.ACTION_IMAGE_CAPTURE).putExtra(MediaStore.EXTRA_OUTPUT, photo).addFlags(lend);
            take.setClipData(ClipData.newRawUri(null, photo));
            i.putExtra(Intent.EXTRA_INITIAL_INTENTS, new Intent[] {take});
        }
        try { startActivityForResult(i, CHOOSE); }
        catch (ActivityNotFoundException e) { got(null); }
    }
    @Override protected void onActivityResult(int code, int result, Intent data) {
        super.onActivityResult(code, result, data);
        if (code != CHOOSE) return;
        Uri[] files = result == RESULT_OK ? WebChromeClient.FileChooserParams.parseResult(result, data) : null;
        if ((files == null || files.length == 0) && photo != null && Files.filled(this, photo)) files = new Uri[] {photo};
        got(files);
    }
    private void got(Uri[] files) {
        if (chosen != null) chosen.onReceiveValue(files);
        chosen = null;
        photo = null;
    }
}
