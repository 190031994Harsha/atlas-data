package in.bharatatlas.trial;

import android.content.Context;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.net.Uri;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.webkit.WebResourceResponse;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/** The Android side of the kept regions: JSON, network state, answers for the WebView. All the work is in PackStore. */
final class Packs {
    /** Besides the site itself: heights of Mapterhorn and pictures of NASA, both free to keep. */
    private static final Set<String> OTHERS = Set.of("tiles.mapterhorn.com", "gibs.earthdata.nasa.gov");

    private final PackStore store;
    private final File dir;
    private final ConnectivityManager net;
    private final Handler main = new Handler(Looper.getMainLooper());
    private final Set<String> loading = new HashSet<>();
    private volatile boolean valid, metered;
    private volatile long offlineUntil;
    private int failures;

    Packs(Context context) {
        Context c = context.getApplicationContext();
        dir = new File(c.getFilesDir(), "packs");
        store = new PackStore(dir, this::told, u -> allowed(c, u), u -> !OTHERS.contains(host(u)), dir::getUsableSpace, Packs::fits);
        net = c.getSystemService(ConnectivityManager.class);
        look(net.getNetworkCapabilities(net.getActiveNetwork()));
        net.registerDefaultNetworkCallback(new ConnectivityManager.NetworkCallback() {
            @Override public void onCapabilitiesChanged(Network n, NetworkCapabilities now) { look(now); }
            @Override public void onLost(Network n) { look(null); }
        });
        store.resume();
    }
    private void look(NetworkCapabilities now) {
        boolean was = valid;
        valid = now != null && now.hasCapability(NetworkCapabilities.NET_CAPABILITY_INTERNET) && now.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED);
        metered = now != null && !now.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_METERED);
        if (valid && !was) { synchronized (this) { failures = 0; offlineUntil = 0; } store.wake(); }
    }

    // ---------- the net ----------
    /** True without a net that works, and for a minute after two failures in a row. */
    boolean offline() { return !valid || SystemClock.elapsedRealtime() < offlineUntil; }
    synchronized void failed() { if (++failures >= 2) { failures = 0; offlineUntil = SystemClock.elapsedRealtime() + 60_000; } }
    synchronized void worked() { failures = 0; offlineUntil = 0; }

    // ---------- answers ----------
    /** Is this small file kept? Then the net is asked with a short limit only. */
    boolean has(String url) { return store.has(url); }
    /** Null: not kept, or kept from another version of the tile file than the page uses. */
    WebResourceResponse answer(String url, String range) {
        PackStore.Answer a = store.answer(url, range);
        if (a == null) return null;
        String reason = a.status == 200 ? "OK" : a.status == 206 ? "Partial Content" : "Not Found";
        return new WebResourceResponse(a.mime, a.mime.endsWith("json") ? "utf-8" : null, a.status, reason, a.headers, a.body);
    }
    /** [[path, version]...] of the catalogue that the page uses; an empty list when a page begins. */
    void catalog(String json) {
        try {
            JSONArray all = new JSONArray(json);
            Map<String, String> m = new HashMap<>();
            for (int i = 0; i < all.length(); i++) { JSONArray one = all.getJSONArray(i); m.put(one.getString(0), one.getString(1)); }
            store.catalog(m.isEmpty() ? null : m);
        } catch (JSONException e) { store.catalog(null); }
    }
    /** The version as `versionOf` in packs.ts makes it: bytes of the whole file and the day it was built. */
    private static boolean fits(byte[] catalog, Map<String, String> versions) {
        try {
            JSONArray files = new JSONObject(new String(catalog, StandardCharsets.UTF_8)).getJSONArray("files");
            Map<String, String> now = new HashMap<>();
            for (int i = 0; i < files.length(); i++) {
                JSONObject f = files.getJSONObject(i), pieces = f.optJSONObject("pieces");
                now.put(f.getString("path"), (pieces != null ? pieces.getLong("total") : f.optLong("bytes", 0)) + "-" + f.optString("built_at", ""));
            }
            for (Map.Entry<String, String> v : versions.entrySet()) if (!v.getValue().equals(now.get(v.getKey()))) return false;
            return true;
        } catch (JSONException e) { return false; }
    }

    // ---------- the list ----------
    String list() {
        JSONArray out = new JSONArray();
        try {
            for (PackStore.Info i : store.list()) {
                JSONObject o = new JSONObject(i.meta);
                o.put("id", i.id).put("saved", i.saved).put("bytes", i.bytes).put("state", i.state).put("part", i.part).put("why", i.why == null ? JSONObject.NULL : i.why).put("fits", i.fits);
                out.put(o);
            }
        } catch (JSONException e) { /* what is there so far */ }
        return out.toString();
    }
    /** {"id","name","size","stamp","jobs":[[url, from, to, version, about]...]}. Everything but the jobs comes back in `list`. */
    void start(String json) {
        String id = "";
        try {
            JSONObject o = new JSONObject(json);
            id = o.getString("id");
            JSONArray all = o.getJSONArray("jobs");
            List<PackStore.Job> jobs = new ArrayList<>(all.length());
            for (int i = 0; i < all.length(); i++) { JSONArray j = all.getJSONArray(i); jobs.add(new PackStore.Job(j.getString(0), j.getLong(1), j.getLong(2), j.optString(3, ""), j.optLong(4, 0))); }
            o.remove("jobs");
            store.start(id, o.toString(), jobs);
            screen(id, true);
        } catch (JSONException | IOException | RuntimeException e) {
            told(id, 0, PackStore.BROKEN, 0, dir.getUsableSpace() < 5_000_000 ? PackStore.WHY_FULL : PackStore.WHY_FAILED);
        }
    }
    void stop(String id) { store.stop(id); screen(id, false); }
    void drop(String id) { store.drop(id); screen(id, false); }
    String room() {
        try { return new JSONObject().put("free", dir.getUsableSpace()).put("metered", metered).put("online", !offline()).toString(); } catch (JSONException e) { return "{}"; }
    }

    private void told(String id, double part, String state, long bytes, String why) {
        try {
            Bridge.tell("pack", new JSONObject().put("id", id).put("part", part).put("state", state).put("bytes", bytes).put("why", why == null ? JSONObject.NULL : why).toString());
        } catch (JSONException e) { /* numbers that JSON does not know cannot come up */ }
        screen(id, PackStore.LOADING.equals(state) && !PackStore.WHY_NET.equals(why));
    }
    /** The screen stays on while something is loading: with it off the phone would cut the line after some minutes. */
    private void screen(String id, boolean busy) {
        main.post(() -> {
            boolean before = !loading.isEmpty();
            if (busy) loading.add(id); else loading.remove(id);
            MainActivity a = Bridge.activity();
            if (a == null || before == !loading.isEmpty()) return;
            android.view.View v = a.findViewById(android.R.id.content);
            if (v != null) v.setKeepScreenOn(!loading.isEmpty());
        });
    }

    /** A new window while something is loading. Main thread. */
    void window(MainActivity a) {
        android.view.View v = a.findViewById(android.R.id.content);
        if (v != null && !loading.isEmpty()) v.setKeepScreenOn(true);
    }

    private static String host(String url) { String h = Uri.parse(url).getHost(); return h == null ? "" : h.toLowerCase(java.util.Locale.ROOT); }
    /** Only https, only our own site and the two servers above. */
    private static boolean allowed(Context c, String url) {
        Uri u = Uri.parse(url);
        if (!"https".equals(u.getScheme()) || u.getUserInfo() != null || (u.getPort() != -1 && u.getPort() != 443)) return false;
        return OTHERS.contains(host(url)) || Site.of(c).mine(u);
    }
}
