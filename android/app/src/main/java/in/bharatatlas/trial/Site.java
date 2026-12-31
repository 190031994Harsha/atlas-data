package in.bharatatlas.trial;

import android.content.Context;
import android.content.SharedPreferences;
import android.net.Uri;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.FilterInputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Where the site lives and what of it lies in the package. The account name in the address stands in no file of ours: the package knows only the number
 * of the public repository, and the present name is asked for once. The address is never logged and never shown.
 */
final class Site {
    enum Answer { FOUND, NO_NET, LATER }
    interface Found { void done(Answer a); }

    private static final String KEY = "address", ROOT = "site";
    private static final int SMALL = 8 << 20, PATIENCE = 5_000;
    private static final Pattern FROM = Pattern.compile("bytes=(\\d+)-\\d*");
    private static Site one;

    private final Context app;
    private final SharedPreferences kept;
    private volatile Uri base;
    private volatile Set<String> packed;
    /** Who waits for the address; a window that was opened anew waits too. Null: nobody asks. */
    private List<Found> waiting;

    private Site(Context c) {
        app = c.getApplicationContext();
        kept = app.getSharedPreferences("atlas", Context.MODE_PRIVATE);
        String address = BuildConfig.SITE.isEmpty() ? kept.getString(KEY, null) : BuildConfig.SITE;
        if (address != null) base = Uri.parse(address);
    }
    static synchronized Site of(Context c) {
        if (one == null) one = new Site(c);
        return one;
    }

    // ---- the address ----
    boolean known() { return base != null; }

    /** Asks for the present name of the repository. The answer comes on the main thread; the address is then kept for good. */
    void find(Found then) {
        synchronized (this) {
            if (waiting != null) { waiting.add(then); return; }
            waiting = new ArrayList<>();
            waiting.add(then);
        }
        new Thread(() -> {
            Answer a = ask();
            List<Found> all;
            synchronized (this) { all = waiting; waiting = null; }
            Bridge.MAIN.post(() -> { for (Found f : all) f.done(a); });
        }, "address").start();
    }
    private Answer ask() {
        if (known()) return Answer.FOUND;
        HttpURLConnection c = null;
        try {
            c = (HttpURLConnection) new URL("https://api.github.com/repositories/" + BuildConfig.REPO_ID).openConnection();
            c.setConnectTimeout(10_000);
            c.setReadTimeout(10_000);
            c.setRequestProperty("User-Agent", "atlas-trial");
            c.setRequestProperty("Accept", "application/vnd.github+json");
            if (c.getResponseCode() != 200) return Answer.LATER; // 403 and 429: many phones behind one address have used up the hour
            String[] name = new JSONObject(new String(all(c.getInputStream(), 1 << 20, 10_000), "UTF-8")).getString("full_name").split("/");
            if (name.length != 2 || !name[0].matches("[A-Za-z0-9-]+") || !name[1].matches("[\\w.-]+")) return Answer.LATER;
            String address = "https://" + name[0].toLowerCase(Locale.ROOT) + ".github.io/" + name[1] + "/";
            kept.edit().putString(KEY, address).apply();
            base = Uri.parse(address);
            return Answer.FOUND;
        } catch (IOException e) {
            // Only the kinds of the faults, never their words: these hold the address.
            Throwable why = e.getCause();
            MainActivity.probe("no address: " + e.getClass().getSimpleName() + (why == null ? "" : " by " + why.getClass().getSimpleName()));
            return Answer.NO_NET;
        } catch (JSONException | RuntimeException e) { // a page of a hotel or of the provider instead of the answer
            return Answer.LATER;
        } finally { if (c != null) c.disconnect(); }
    }

    /** `rest`: what follows our address, for example "about.html" or "#v=9/16/80". */
    String address(String rest) { return base + rest; }
    /** The part after our address, empty for foreign ones. This, not the whole address, is kept over the death of the process. */
    String rest(String url) { return url != null && base != null && mine(Uri.parse(url)) ? url.substring(Math.min(url.length(), base.toString().length())) : ""; }
    boolean mine(Uri u) {
        Uri b = base;
        if (b == null || !"https".equals(u.getScheme()) || !b.getAuthority().equalsIgnoreCase(u.getAuthority()) || u.getPath() == null) return false;
        return u.getPath().startsWith(b.getPath()) && !u.getPath().contains("/../");
    }
    String path() { return known() ? base.getPath() : "/"; }
    /** Data to take home, not a page: the browser of the phone loads it. */
    boolean file(Uri u) { return mine(u) && inside(u).matches("(data|tiles)/.+"); }
    private String inside(Uri u) { return u.getPath().substring(base.getPath().length()); }

    // ---- what is packed, what is kept, and the net ----
    /** Called on threads of the WebView. Null: the WebView asks the net itself. */
    WebResourceResponse intercept(WebResourceRequest q) {
        WebResourceResponse r = answer(q);
        asked.incrementAndGet();
        if (r == null) outside.incrementAndGet();
        return r;
    }
    /** How many requests the page made, and how many of them the app left to the net; for the tests. */
    static final AtomicInteger asked = new AtomicInteger(), outside = new AtomicInteger();
    private WebResourceResponse answer(WebResourceRequest q) {
        Uri u = q.getUrl();
        String method = q.getMethod();
        boolean ours = mine(u);
        // No foreign page and no foreign frame, however it was called: they would see AtlasNative.
        if (!ours && (q.isForMainFrame() || header(q, "Accept").contains("text/html"))) return empty(403, "Forbidden", new HashMap<>());
        if (ours && method.equals("GET")) {
            String path = inside(u).isEmpty() ? "index.html" : inside(u);
            if (path.equals("sw.js")) return empty(404, "Not Found", new HashMap<>());
            if (packed().contains(path)) {
                try { return fromPackage(path); } catch (IOException e) { /* then from the net */ }
            }
        }
        if (!"https".equals(u.getScheme())) return null;
        Packs packs = Bridge.packs(app);
        String url = u.buildUpon().fragment(null).build().toString(), range = header(q, "Range");
        if (!packs.has(url)) return null;
        if (method.equals("OPTIONS")) return allowed();
        if (!method.equals("GET")) return null;
        // Tiles do not change under one version: Packs answers at once if its version is that of the catalogue in use, null otherwise. Small files are fresher from the net.
        if (!range.isEmpty()) return ranged(packs.answer(url, range), range);
        WebResourceResponse fresh = packs.offline() ? null : fetch(url, packs);
        return fresh != null ? fresh : packs.answer(url, null);
    }

    private static String header(WebResourceRequest q, String name) {
        Map<String, String> all = q.getRequestHeaders();
        if (all != null) for (Map.Entry<String, String> h : all.entrySet()) if (h.getKey().equalsIgnoreCase(name) && h.getValue() != null) return h.getValue();
        return "";
    }

    private Set<String> packed() {
        Set<String> all = packed;
        if (all == null) { all = new HashSet<>(); list("", all); packed = all; }
        return all;
    }
    private void list(String folder, Set<String> into) {
        try {
            String[] names = app.getAssets().list(folder.isEmpty() ? ROOT : ROOT + "/" + folder);
            if (names == null) return;
            for (String n : names) {
                String p = folder.isEmpty() ? n : folder + "/" + n;
                if (n.contains(".")) into.add(p); else list(p, into);
            }
        } catch (IOException e) { /* nothing packed: everything from the net */ }
    }
    private WebResourceResponse fromPackage(String path) throws IOException {
        Map<String, String> h = new HashMap<>();
        // Names of files in assets/ hold a mark of their content, the others change with the next package.
        h.put("Cache-Control", path.startsWith("assets/") ? "public, max-age=31536000, immutable" : "no-cache");
        h.put("X-Content-Type-Options", "nosniff");
        String kind = kind(path);
        if (kind.equals("text/html")) h.put("Content-Security-Policy", "frame-src 'self' blob:; object-src 'none'; base-uri 'self'");
        boolean text = kind.startsWith("text/") || kind.contains("json") || kind.contains("svg");
        return new WebResourceResponse(kind, text ? "utf-8" : null, 200, "OK", h, app.getAssets().open(ROOT + "/" + path));
    }
    static String kind(String name) {
        switch (name.substring(name.lastIndexOf('.') + 1).toLowerCase(Locale.ROOT)) {
            case "html": return "text/html";
            case "js": case "mjs": return "text/javascript";
            case "css": return "text/css";
            case "json": return "application/json";
            case "geojson": return "application/geo+json";
            case "webmanifest": return "application/manifest+json";
            case "svg": return "image/svg+xml";
            case "png": return "image/png";
            case "jpg": case "jpeg": return "image/jpeg";
            case "webp": return "image/webp";
            case "woff2": return "font/woff2";
            case "glb": return "model/gltf-binary";
            case "wasm": return "application/wasm";
            case "mp4": return "video/mp4";
            case "ics": return "text/calendar";
            case "txt": return "text/plain";
            case "csv": return "text/csv";
            default: return "application/octet-stream";
        }
    }

    /** A small file from the net within five seconds in all; null if that fails, then the kept copy serves. Only for addresses of which a copy is kept. */
    private static WebResourceResponse fetch(String url, Packs packs) {
        // Looking up, connecting, head and body have a limit each; this one holds for all together.
        Future<WebResourceResponse> job = ASKING.submit(() -> fetchNow(url, packs));
        try { return job.get(PATIENCE, TimeUnit.MILLISECONDS); }
        catch (TimeoutException e) { packs.failed(); return null; }
        catch (ExecutionException | InterruptedException e) { return null; }
    }
    private static final ExecutorService ASKING = Executors.newCachedThreadPool();
    private static WebResourceResponse fetchNow(String url, Packs packs) {
        HttpURLConnection c = null;
        try {
            c = (HttpURLConnection) new URL(url).openConnection();
            c.setConnectTimeout(PATIENCE);
            c.setReadTimeout(PATIENCE);
            c.setRequestProperty("User-Agent", "atlas-trial");
            if (c.getResponseCode() != 200) return null;
            String type = c.getContentType();
            byte[] body = all(c.getInputStream(), SMALL, PATIENCE);
            packs.worked();
            Map<String, String> h = new HashMap<>();
            h.put("Cache-Control", "no-cache");
            h.put("Access-Control-Allow-Origin", "*");
            return new WebResourceResponse(type == null ? kind(url) : type.split(";")[0].trim(), "utf-8", 200, "OK", h, new ByteArrayInputStream(body));
        } catch (IOException e) {
            packs.failed();
            return null;
        } finally { if (c != null) c.disconnect(); }
    }
    private static byte[] all(InputStream from, int most, long patience) throws IOException {
        long end = System.nanoTime() + patience * 1_000_000L;
        try (InputStream in = from) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] part = new byte[16384];
            for (int n; (n = in.read(part)) >= 0; ) {
                out.write(part, 0, n);
                if (out.size() > most || System.nanoTime() - end > 0) throw new IOException("too large or too slow");
            }
            return out.toByteArray();
        }
    }

    private static WebResourceResponse allowed() {
        Map<String, String> h = new HashMap<>();
        h.put("Access-Control-Allow-Origin", "*");
        h.put("Access-Control-Allow-Methods", "GET, HEAD, OPTIONS");
        h.put("Access-Control-Allow-Headers", "Range, If-Match, If-None-Match, Content-Type");
        h.put("Access-Control-Max-Age", "600");
        return empty(204, "No Content", h);
    }
    private static WebResourceResponse empty(int code, String words, Map<String, String> h) {
        return new WebResourceResponse("text/plain", "utf-8", code, words, h, new ByteArrayInputStream(new byte[0]));
    }

    /** The WebView skips to the start of a range by itself, as if every stream held the whole file. An answer that is already cut out has to let that skip pass. */
    private static WebResourceResponse ranged(WebResourceResponse r, String range) {
        if (r == null || r.getData() == null || r.getStatusCode() != 206) return r;
        Matcher m = FROM.matcher(range.trim());
        if (m.matches()) r.setData(new Cut(r.getData(), Long.parseLong(m.group(1))));
        return r;
    }
    static final class Cut extends FilterInputStream {
        private long before;
        Cut(InputStream in, long before) { super(in); this.before = before; }
        /** Unknown on purpose: the WebView would compare the range with it. */
        @Override public int available() { return 0; }
        @Override public long skip(long n) throws IOException {
            if (before <= 0) return super.skip(n);
            long now = Math.min(n, before);
            before -= now;
            return now;
        }
        @Override public int read() throws IOException { before = 0; return super.read(); }
        @Override public int read(byte[] b, int off, int len) throws IOException { before = 0; return super.read(b, off, len); }
    }
}
