package in.bharatatlas.trial;

import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.*;
import java.net.InetSocketAddress;
import java.net.URLDecoder;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import java.util.zip.GZIPOutputStream;

/**
 * Tests of the store without Android and without a library:
 *   javac -d /tmp/j app/src/main/java/in/bharatatlas/trial/PackStore.java test/packs/PackStoreTest.java && java -cp /tmp/j in.bharatatlas.trial.PackStoreTest
 * With `serve PORT FOLDER` it is the kept region behind a small server, for the test in the browser.
 */
public final class PackStoreTest {
    static final byte[] BIG = new byte[3_000_000], SMALL = "{\"a\":\"తెలుగు\"}".repeat(500).getBytes(java.nio.charset.StandardCharsets.UTF_8);
    static final AtomicInteger asked = new AtomicInteger(), sent = new AtomicInteger();
    static volatile String mood = "good";
    static int port, checks;
    static final List<String> events = Collections.synchronizedList(new ArrayList<>());

    static void ok(boolean b, String what) { checks++; if (!b) throw new AssertionError(what + "  events " + events.subList(Math.max(0, events.size() - 5), events.size())); }
    static String at(String p) { return "http://127.0.0.1:" + port + p; }

    static void handle(HttpExchange x) throws IOException {
        asked.incrementAndGet();
        String p = x.getRequestURI().getPath(), range = x.getRequestHeaders().getFirst("Range");
        try (x) {
            if (mood.equals("503")) { x.sendResponseHeaders(503, -1); return; }
            if (mood.equals("slow")) Thread.sleep(150);
            if (p.contains("missing")) { x.sendResponseHeaders(404, -1); return; }
            byte[] b = p.contains("/tiles/") ? BIG : p.endsWith("catalog.json") ? ("{\"v\":\"" + (mood.equals("new") ? "v2" : "v1") + "\"}").getBytes() : SMALL;
            if (range != null && !mood.equals("noranges")) {
                String[] r = range.substring(6).split("-"); int a = Integer.parseInt(r[0]), e = Math.min(b.length - 1, Integer.parseInt(r[1]));
                if (!"identity".equals(x.getRequestHeaders().getFirst("Accept-Encoding"))) throw new IOException("asked for a packed range");
                x.getResponseHeaders().set("Content-Range", "bytes " + a + "-" + e + "/" + b.length);
                x.sendResponseHeaders(206, e - a + 1);
                if (mood.equals("cut") && asked.get() % 3 == 0) { x.getResponseBody().write(b, a, (e - a) / 2); x.getResponseBody().flush(); return; }
                x.getResponseBody().write(b, a, e - a + 1); sent.addAndGet(e - a + 1); return;
            }
            if (range == null && p.endsWith(".json")) { ByteArrayOutputStream o = new ByteArrayOutputStream(); try (GZIPOutputStream g = new GZIPOutputStream(o)) { g.write(b); } b = o.toByteArray(); x.getResponseHeaders().set("Content-Encoding", "gzip"); }
            x.sendResponseHeaders(200, b.length); x.getResponseBody().write(b);
        } catch (InterruptedException e) { throw new IOException(e); }
    }
    static final AtomicLong room = new AtomicLong(Long.MAX_VALUE);
    static PackStore open(File d) {
        PackStore s = new PackStore(d, (id, part, state, bytes, why) -> events.add(id + " " + state + " " + why), u -> u.startsWith("http://127.0.0.1"), u -> !u.contains("/other/"), room::get,
            (c, v) -> v.isEmpty() || v.containsValue(new String(c).replaceAll(".*\"(v\\d)\".*", "$1")));
        s.pause = 20; s.waitForNet = 100; s.timeout = 3000;
        return s;
    }
    static List<PackStore.Job> jobs(int ranges, String version) {
        List<PackStore.Job> l = new ArrayList<>();
        l.add(new PackStore.Job(at("/data/catalog.json"), 0, -1, "", 100));
        l.add(new PackStore.Job(at("/data/small.json"), 0, -1, "", 100));
        l.add(new PackStore.Job(at("/data/missing.json"), 0, -1, "", 100));
        l.add(new PackStore.Job(at("/other/missing.webp"), 0, -1, "", 100));
        for (int i = 0; i < ranges; i++) l.add(new PackStore.Job(at("/tiles/base.pmtiles/000000"), i * 60_000L, i * 60_000L + 10_000, version, 10_000)); // gaps of 50,000 stay gaps
        l.add(new PackStore.Job(at("/tiles/base.pmtiles/000001"), 0, 1000, version, 1000));
        l.add(new PackStore.Job(at("/tiles/base.pmtiles/000001"), 1000, 2000, version, 1000));
        l.add(new PackStore.Job(at("/tiles/base.pmtiles/000001"), 20_000, 21_000, version, 1000));
        return l;
    }
    static PackStore.Info info(PackStore s, String id) { for (PackStore.Info i : s.list()) if (i.id.equals(id)) return i; return null; }
    static void until(BooleanSupplierX b, String what) throws Exception { for (int i = 0; i < 1000; i++) { if (b.get()) return; Thread.sleep(10); } ok(false, "waited for " + what); }
    interface BooleanSupplierX { boolean get() throws Exception; }
    static byte[] body(PackStore.Answer a) throws IOException { return a.body.readAllBytes(); }
    static void wipe(File f) { File[] l = f.listFiles(); if (l != null) for (File x : l) wipe(x); f.delete(); }

    public static void main(String[] args) throws Exception {
        if (args.length > 0 && args[0].equals("serve")) { serve(Integer.parseInt(args[1]), new File(args[2])); return; }
        new Random(7).nextBytes(BIG);
        HttpServer web = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 50); web.setExecutor(Executors.newCachedThreadPool()); web.createContext("/", PackStoreTest::handle); web.start(); port = web.getAddress().getPort();
        File d = Files.createTempDirectory("packs").toFile();
        String tile = at("/tiles/base.pmtiles/000000"), second = at("/tiles/base.pmtiles/000001");

        // joining
        ok(PackStore.joined(jobs(10, "v1")).size() == 4 + 10 + 1, "neighbours are joined"); ok(PackStore.isCatalog(PackStore.joined(jobs(10, "v1")).get(14).url), "catalogue last");
        // the whole way
        PackStore s = open(d); s.start("d:506", "{}", jobs(40, "v1"));
        until(() -> info(s, "d:506").state.equals("ready"), "ready");
        ok(s.has(at("/data/small.json")) && s.has(tile) && !s.has(at("/data/else.json")) && !s.has(at("/other/missing.webp")), "has");
        ok(Arrays.equals(body(s.answer(at("/data/small.json"), null)), SMALL), "small file unpacked"); ok(s.answer(at("/data/missing.json"), null).status == 404, "what the site has not is known");
        ok(s.answer(tile, "bytes=0-99") == null, "no range before the page has named its versions");
        ok(s.answer(at("/data/catalog.json"), null).status == 200, "catalogue");
        PackStore.Answer a = s.answer(tile, "bytes=60010-60109");
        ok(a.status == 206 && a.headers.get("Content-Range").equals("bytes 60010-60109/3000000") && a.headers.get("Content-Length").equals("100") && a.headers.get("Accept-Ranges").equals("bytes") && a.headers.get("Access-Control-Allow-Origin").equals("*") && !a.headers.containsKey("ETag"), "headers " + a.headers);
        ok(Arrays.equals(body(a), Arrays.copyOfRange(BIG, 60010, 60110)), "bytes"); ok(Arrays.equals(body(s.answer(second, "bytes=500-1700")), Arrays.copyOfRange(BIG, 500, 1701)), "over a seam");
        ok(s.answer(tile, "bytes=9000-10500") == null && s.answer(tile, "bytes=15000-15010") == null && s.answer(tile, null) == null, "gaps are not answered");
        s.catalog(Map.of("tiles/base.pmtiles", "v9")); ok(s.answer(tile, "bytes=0-99") == null && !info(s, "d:506").fits, "another version is never mixed in");
        s.catalog(Map.of("tiles/base.pmtiles", "v1")); ok(s.answer(tile, "bytes=0-99") != null && info(s, "d:506").fits, "same version");
        ok(body(s.answer(at("/data/small.json"), "bytes=10-19")).length == 10, "range of a small file");
        // many threads
        ExecutorService pool = Executors.newFixedThreadPool(16); List<Future<Boolean>> f = new ArrayList<>(); long t0 = System.nanoTime();
        for (int i = 0; i < 40_000; i++) { int k = i % 40; f.add(pool.submit(() -> Arrays.equals(body(s.answer(tile, "bytes=" + (k * 60000 + k) + "-" + (k * 60000 + 999))), Arrays.copyOfRange(BIG, k * 60000 + k, k * 60000 + 1000)))); }
        for (Future<Boolean> x : f) ok(x.get(), "threads"); System.out.println("40000 answers, 16 threads: " + (System.nanoTime() - t0) / 1_000_000 + " ms");
        s.close();
        // opened again
        PackStore s2 = open(d); ok(info(s2, "d:506").state.equals("ready"), "still there"); s2.answer(at("/data/catalog.json"), null); ok(s2.answer(tile, "bytes=0-99") != null, "after opening again");
        // interrupted, the app killed in the middle, damaged end, goes on
        mood = "slow"; int before = asked.get(); s2.start("d:745", "{}", jobs(45, "v1")); Thread.sleep(900); s2.close(); Thread.sleep(300);
        int first = asked.get() - before; File half = Objects.requireNonNull(d.listFiles((x, n) -> n.endsWith(".new")))[0];
        try (FileOutputStream o = new FileOutputStream(new File(half, "index.bin"), true)) { o.write(new byte[20]); } try (FileOutputStream o = new FileOutputStream(new File(half, "data.bin"), true)) { o.write(new byte[777]); }
        mood = "good"; before = asked.get(); PackStore s3 = open(d); double part = info(s3, "d:745").part; ok(part > 0.05 && part < 1, "part is kept " + part); s3.resume(); until(() -> info(s3, "d:745").state.equals("ready"), "goes on");
        int rest = asked.get() - before; ok(rest < 51 && first + rest < 51 + 4, "nothing twice: " + first + " + " + rest); s3.answer(at("/data/catalog.json"), null);
        for (int k = 0; k < 45; k++) ok(Arrays.equals(body(s3.answer(tile, "bytes=" + k * 60000 + "-" + (k * 60000 + 9999))), Arrays.copyOfRange(BIG, k * 60000, k * 60000 + 10000)), "bytes after going on " + k);
        // lines that break, servers that ignore ranges, 503
        mood = "cut"; s3.start("d:1", "{}", jobs(30, "v1")); until(() -> info(s3, "d:1").state.equals("ready"), "broken lines"); mood = "noranges"; s3.start("d:2", "{}", jobs(5, "v1")); until(() -> info(s3, "d:2").state.equals("ready"), "server without ranges");
        ok(Arrays.equals(body(s3.answer(tile, "bytes=60000-60009")), Arrays.copyOfRange(BIG, 60000, 60010)), "right part of a whole answer");
        mood = "503"; s3.start("d:3", "{}", jobs(5, "v1")); until(() -> info(s3, "d:3").state.equals("broken"), "503"); ok("failed".equals(info(s3, "d:3").why), "why"); mood = "good"; s3.start("d:3", "{}", jobs(5, "v1")); until(() -> info(s3, "d:3").state.equals("ready"), "tried again");
        // published anew while loading; the old copy goes on serving
        mood = "new"; long saved = info(s3, "d:3").saved; s3.start("d:3", "{}", jobs(6, "v1")); until(() -> "gone".equals(info(s3, "d:3").why), "newer catalogue is seen"); ok(s3.answer(tile, "bytes=0-9") != null, "old copy serves"); s3.stop("d:3"); ok(info(s3, "d:3").state.equals("ready") && info(s3, "d:3").saved == saved, "old copy stays");
        s3.start("d:3", "{}", jobs(6, "v2")); until(() -> info(s3, "d:3").state.equals("ready"), "renewed"); mood = "good";
        // full: before the start and in the middle
        room.set(1000); s3.start("d:4", "{}", jobs(5, "v1")); until(() -> "full".equals(info(s3, "d:4").why), "full"); room.set(Long.MAX_VALUE); s3.start("d:4", "{}", jobs(5, "v1")); until(() -> info(s3, "d:4").state.equals("ready"), "room again");
        // stop, delete, foreign addresses
        mood = "slow"; s3.start("d:5", "{}", jobs(45, "v1")); Thread.sleep(200); s3.stop("d:5"); ok(info(s3, "d:5") == null, "stopped"); mood = "good";
        for (String id : List.of("d:506", "d:745", "d:1", "d:2", "d:3", "d:4")) s3.drop(id); Thread.sleep(300); ok(s3.list().isEmpty() && !s3.has(tile) && Objects.requireNonNull(d.list()).length == 0, "all gone: " + Arrays.toString(d.list()));
        try { s3.start("x", "{}", List.of(new PackStore.Job("https://example.org/a", 0, -1, "", 1))); ok(false, "foreign"); } catch (IOException e) { ok(true, ""); }
        // the net is away and comes back
        web.stop(0); s3.start("d:6", "{}", jobs(5, "v1")); until(() -> "net".equals(info(s3, "d:6").why) && info(s3, "d:6").state.equals("loading"), "waits for the net");
        HttpServer again = HttpServer.create(new InetSocketAddress("127.0.0.1", port), 50); again.setExecutor(Executors.newCachedThreadPool()); again.createContext("/", PackStoreTest::handle); again.start(); s3.wake(); until(() -> info(s3, "d:6").state.equals("ready"), "net again");
        s3.close(); wipe(d);
        if (args.length > 0) full(new File(args[0]), again); // a folder on a tiny file system
        System.out.println("ok, " + checks + " checks"); System.exit(0);
    }
    /** A disk that is really full. */
    static void full(File d, HttpServer web) throws Exception {
        PackStore s = open(d); s.start("d:7", "{}", jobs(45, "v1")); until(() -> "full".equals(info(s, "d:7").why), "a disk that is full"); ok(info(s, "d:7").part > 0.1, "what fits is kept"); s.stop("d:7"); s.close(); System.out.println("full disk seen");
    }

    /** POST /start?id=..  one job a line: address TAB from TAB to TAB version TAB about. GET /list, /drop?id=, /catalog (POST lines path TAB version), everything else: /get?url=..&range=.. */
    static void serve(int port, File dir) throws Exception {
        PackStore s = new PackStore(dir, (id, part, state, bytes, why) -> { }, u -> true, u -> u.contains("//localhost"), dir::getUsableSpace, (c, v) -> true); s.pause = 200; s.resume();
        HttpServer web = HttpServer.create(new InetSocketAddress("127.0.0.1", port), 200); web.setExecutor(Executors.newFixedThreadPool(16));
        web.createContext("/", x -> { try (x) {
            Map<String, String> q = new HashMap<>(); String raw = x.getRequestURI().getRawQuery(); if (raw != null) for (String p : raw.split("&")) { String[] k = p.split("=", 2); q.put(k[0], URLDecoder.decode(k[1], "UTF-8")); }
            String body = new String(x.getRequestBody().readAllBytes(), "UTF-8"), out = "";
            switch (x.getRequestURI().getPath()) {
                case "/start": { List<PackStore.Job> l = new ArrayList<>(); for (String t : body.split("\n")) { String[] c = t.split("\t", -1); l.add(new PackStore.Job(c[0], Long.parseLong(c[1]), Long.parseLong(c[2]), c[3], Long.parseLong(c[4]))); } s.start(q.get("id"), q.get("meta"), l); break; }
                case "/list": { StringBuilder b = new StringBuilder("["); for (PackStore.Info i : s.list()) b.append(b.length() > 1 ? "," : "").append(i.meta, 0, i.meta.length() - 1).append(",\"id\":\"" + i.id + "\",\"saved\":" + i.saved + ",\"bytes\":" + i.bytes + ",\"part\":" + i.part + ",\"state\":\"" + i.state + "\",\"fits\":" + i.fits + ",\"why\":" + (i.why == null ? "null" : "\"" + i.why + "\"") + "}"); out = b + "]"; break; }
                case "/drop": s.drop(q.get("id")); break;
                case "/stop": s.stop(q.get("id")); break;
                case "/catalog": { Map<String, String> m = new HashMap<>(); for (String t : body.split("\n")) if (t.contains("\t")) m.put(t.split("\t")[0], t.split("\t", -1)[1]); s.catalog(m.isEmpty() ? null : m); break; }
                case "/get": { PackStore.Answer a = s.answer(q.get("url"), q.get("range")); if (a == null) { x.sendResponseHeaders(410, -1); return; } a.headers.forEach((k, v) -> { if (!k.equals("Content-Length")) x.getResponseHeaders().set(k, v); }); x.getResponseHeaders().set("Content-Type", a.mime); x.sendResponseHeaders(a.status, a.length == 0 ? -1 : a.length); if (a.length > 0) a.body.transferTo(x.getResponseBody()); return; }
                default: x.sendResponseHeaders(400, -1); return;
            }
            byte[] b = out.getBytes("UTF-8"); x.sendResponseHeaders(200, b.length == 0 ? -1 : b.length); if (b.length > 0) x.getResponseBody().write(b);
        } catch (Exception e) { e.printStackTrace(); } });
        web.start(); System.out.println("up");
    }
}
