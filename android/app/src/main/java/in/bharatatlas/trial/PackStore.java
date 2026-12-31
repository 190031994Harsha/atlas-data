package in.bharatatlas.trial;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.EOFException;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.RandomAccessFile;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.function.LongSupplier;
import java.util.function.Predicate;
import java.util.zip.CRC32;
import java.util.zip.GZIPInputStream;

/**
 * Regions kept on the phone. No Android classes here, so that it is tested on any computer (android/test/packs).
 * Each region has a folder: `plan.bin` (what is wanted), `data.bin` (grows), `index.bin` (one line for each finished job).
 * A line is written after its bytes, so whatever stops the program, the finished part is good and the rest goes on later.
 * A region that is loaded again lies in `<folder>.new` until it is complete; the older copy serves until then.
 */
final class PackStore {
    /** `to` = -1: the whole file. `version` is empty for files that are not cut into ranges. `about`: bytes that are expected. */
    static final class Job {
        final String url, version; final long from, to, about;
        Job(String url, long from, long to, String version, long about) { this.url = url; this.from = from; this.to = to; this.version = version; this.about = about; }
        boolean whole() { return to < 0; }
    }
    static final class Info { String id, meta, state, why; long saved, bytes; double part; boolean fits; }
    static final class Answer {
        final int status; final String mime; final long length; final Map<String, String> headers; final InputStream body;
        Answer(int status, String mime, byte[] bytes, Map<String, String> headers) {
            this.status = status; this.mime = mime; this.length = bytes.length; this.headers = headers; this.body = new ByteArrayInputStream(bytes);
        }
    }
    /** Reads the catalogue: does it still name the versions that were loaded? */
    interface Check { boolean fits(byte[] catalog, Map<String, String> versions); }
    interface Ear { void pack(String id, double part, String state, long bytes, String why); }

    static final String LOADING = "loading", READY = "ready", BROKEN = "broken";
    static final String WHY_FULL = "full", WHY_GONE = "gone", WHY_FAILED = "failed", WHY_NET = "net";
    private static final int THREADS = 3, TRIES = 4, GAP = 32_768, MOST = 4_000_000, SPARE = 30_000_000, MAGIC = 0x41504b32;
    private static final int PLAIN = 0, PACKED = 1, ABSENT = 2, SKIPPED = 3, LINE = 45;

    private final File dir;
    private final Ear ear;
    private final Predicate<String> allowed, own;
    private final LongSupplier free;
    private final Check check;
    private final Object net = new Object();
    private final Map<String, Region> ready = new HashMap<>(), loading = new HashMap<>();
    /** Regions that serve, newest first. Replaced as a whole, so that many threads read it without a lock. */
    private volatile List<Region> serving = new ArrayList<>();
    /** Path of a tile file to its version, as the page of now uses them. Null: not known yet, then no range is answered. */
    private volatile Map<String, String> wanted;
    private volatile boolean closed;
    /** Shorter in tests. */
    int pause = 1500, waitForNet = 30_000, timeout = 20_000;

    /** `own` tells the addresses of the site itself: they must be there; a square of another server may be missing. */
    PackStore(File dir, Ear ear, Predicate<String> allowed, Predicate<String> own, LongSupplier free, Check check) {
        this.dir = dir; this.ear = ear; this.allowed = allowed; this.own = own; this.free = free; this.check = check;
        dir.mkdirs();
        File[] all = dir.listFiles(File::isDirectory);
        if (all != null) for (File f : all) {
            if (f.getName().endsWith(".old") || !new File(f, "plan.bin").exists()) { wipe(f); continue; }
            try {
                Region r = Region.open(f);
                if (new File(f, "done").exists() && r.done()) { if (f.getName().endsWith(".new")) r = moveIn(r); ready.put(r.id, r); }
                else loading.put(r.id, r); // also one that has all its bytes but was not yet looked through
            } catch (IOException | RuntimeException e) { wipe(f); }
        }
        sort();
    }

    /** Goes on with what was not finished. */
    void resume() {
        synchronized (this) { for (Region r : loading.values()) if (!WHY_FULL.equals(r.why) || free.getAsLong() > r.missing() + SPARE) run(r); }
    }
    /** The net is back: do not wait any longer. */
    void wake() { synchronized (net) { net.notifyAll(); } }
    void close() {
        closed = true; wake();
        synchronized (this) { for (Region r : loading.values()) r.halt(); for (Region r : loading.values()) r.shut(); for (Region r : ready.values()) r.shut(); }
    }

    // ---------- the list ----------
    synchronized List<Info> list() {
        List<Info> out = new ArrayList<>();
        for (Region r : ready.values()) if (!loading.containsKey(r.id)) out.add(r.info(READY, fits(r)));
        for (Region r : loading.values()) out.add(r.info(r.why != null && !WHY_NET.equals(r.why) ? BROKEN : LOADING, true));
        out.sort(Comparator.comparingLong((Info i) -> -i.saved).thenComparing(i -> i.id));
        return out;
    }

    /** Begins, or goes on if the same list was begun before. */
    synchronized void start(String id, String meta, List<Job> jobs) throws IOException {
        for (Job j : jobs) if (!allowed.test(j.url)) throw new IOException("address not allowed");
        if (jobs.isEmpty()) throw new IOException("empty");
        List<Job> plan = joined(jobs);
        Region old = loading.get(id);
        if (old != null) {
            if (same(old.jobs, plan)) { old.why = null; run(old); wake(); return; }
            old.halt(); old.shut(); loading.remove(id); wipe(old.dir);
        }
        File f = new File(dir, folder(id) + ".new");
        wipe(f);
        Region r = Region.make(f, id, meta, plan);
        loading.put(id, r);
        run(r);
    }
    synchronized void stop(String id) {
        Region r = loading.remove(id);
        if (r != null) { r.halt(); r.shut(); wipe(r.dir); }
    }
    synchronized void drop(String id) {
        stop(id);
        Region r = ready.remove(id);
        if (r != null) { sort(); r.shut(); wipe(r.dir); }
    }

    /** Neighbours of one address with a small gap become one job. The catalogue comes last: if it still names the same versions, all parts fit together. */
    static List<Job> joined(List<Job> jobs) {
        Map<String, List<Job>> by = new HashMap<>();
        List<Job> out = new ArrayList<>();
        List<String> order = new ArrayList<>();
        for (Job j : jobs) { List<Job> l = by.get(j.url); if (l == null) { by.put(j.url, l = new ArrayList<>()); order.add(j.url); } l.add(j); }
        Job last = null;
        for (String url : order) {
            List<Job> l = by.get(url);
            Job whole = null;
            for (Job j : l) if (j.whole()) whole = j;
            if (whole != null) { if (isCatalog(url)) last = whole; else out.add(whole); continue; }
            l.sort(Comparator.comparingLong(j -> j.from));
            Job now = null;
            for (Job j : l) {
                if (j.to <= j.from) continue;
                if (now != null && j.version.equals(now.version) && (j.from < now.to || (j.from - now.to <= GAP && j.to - now.from <= MOST))) {
                    long to = Math.max(now.to, j.to);
                    now = new Job(url, now.from, to, now.version, to - now.from);
                } else { if (now != null) out.add(now); now = new Job(url, j.from, j.to, j.version, j.to - j.from); }
            }
            if (now != null) out.add(now);
        }
        if (last != null) out.add(last);
        return out;
    }
    private static boolean same(List<Job> a, List<Job> b) {
        if (a.size() != b.size()) return false;
        for (int i = 0; i < a.size(); i++) { Job x = a.get(i), y = b.get(i); if (!x.url.equals(y.url) || x.from != y.from || x.to != y.to || !x.version.equals(y.version)) return false; }
        return true;
    }

    // ---------- answers ----------
    /** What the page uses now. Null: a new page begins, nothing is known. */
    synchronized void catalog(Map<String, String> versions) { wanted = versions; }
    /** A page that began without net takes the catalogue of the newest region: from then on its versions count. A page that already has one keeps it. */
    private synchronized void catalogOf(Region r) { if (wanted == null) wanted = r.versions(); }

    /** "https://host/x/tiles/base.pmtiles/000003" belongs to "tiles/base.pmtiles". */
    static String fileOf(String url) {
        int a = url.indexOf("/tiles/"); if (a < 0) return url;
        int b = url.indexOf('/', a + 7);
        return b < 0 ? url.substring(a + 1) : url.substring(a + 1, b);
    }
    private boolean fits(Region r) {
        Map<String, String> w = wanted;
        if (w == null) return true;
        for (Job j : r.jobs) if (!j.whole()) { String v = w.get(fileOf(j.url)); if (v != null && !v.equals(j.version)) return false; }
        return true;
    }
    static boolean isCatalog(String url) { return url.endsWith("/data/catalog.json"); }

    /** Is anything of this address kept, whole or in ranges? Quick, asked for every request of the page. */
    boolean has(String url) {
        String u = clean(url);
        for (Region r : serving) if (r.kept.containsKey(u)) return true;
        return false;
    }
    /** Null: not kept, or kept from another version of the file than the page uses. */
    Answer answer(String url, String range) {
        String u = clean(url);
        long[] ask = range == null || range.isEmpty() ? null : range(range);
        if (range != null && !range.isEmpty() && ask == null) return null;
        for (Region r : serving) {
            try {
                Kept k = r.whole(u);
                if (k != null) {
                    if (k.how == ABSENT) return new Answer(404, "text/plain", new byte[0], headers(0, null));
                    byte[] b = r.bytes(k.at, (int) k.length);
                    if (k.how == PACKED) b = unpack(b, (int) Math.max(64, k.length * 4));
                    if (isCatalog(u)) catalogOf(r);
                    if (ask == null) return new Answer(200, mime(u), b, headers(b.length, null));
                    return cut(u, b, ask);
                }
                if (ask == null || ask[0] < 0) continue;
                Map<String, String> w = wanted;
                if (w == null) return null;
                byte[] b = r.range(u, ask[0], ask[1], w.get(fileOf(u)));
                if (b != null) {
                    long total = r.total(u);
                    return new Answer(206, mime(u), b, headers(b.length, "bytes " + ask[0] + "-" + (ask[0] + b.length - 1) + "/" + (total > 0 ? "" + total : "*")));
                }
            } catch (IOException | RuntimeException e) { /* being deleted, or a broken disk: as if not kept */ }
        }
        return null;
    }
    private static Answer cut(String url, byte[] b, long[] ask) {
        long from = ask[0] < 0 ? Math.max(0, b.length + ask[0]) : ask[0], to = ask[0] < 0 || ask[1] < 0 ? b.length : Math.min(b.length, ask[1]);
        if (from >= to) return null;
        return new Answer(206, mime(url), Arrays.copyOfRange(b, (int) from, (int) to), headers(to - from, "bytes " + from + "-" + (to - 1) + "/" + b.length));
    }
    /** "bytes=5-9" gives 5, 10; "bytes=5-" gives 5, -1; "bytes=-3" gives -3, -1. */
    static long[] range(String s) {
        if (!s.startsWith("bytes=") || s.indexOf(',') >= 0) return null;
        int d = s.indexOf('-', 6);
        try {
            if (d < 0) return null;
            if (d == 6) return new long[] { -Long.parseLong(s.substring(7).trim()), -1 };
            long a = Long.parseLong(s.substring(6, d).trim()); String e = s.substring(d + 1).trim();
            if (e.isEmpty()) return new long[] { a, -1 };
            long b = Long.parseLong(e) + 1;
            return b > a ? new long[] { a, b } : null;
        } catch (NumberFormatException e) { return null; }
    }
    private static Map<String, String> headers(long length, String range) {
        Map<String, String> h = new HashMap<>();
        h.put("Content-Length", "" + length); h.put("Accept-Ranges", "bytes"); h.put("Access-Control-Allow-Origin", "*"); h.put("Cache-Control", "no-store");
        if (range != null) h.put("Content-Range", range);
        return h;
    }
    static String mime(String url) {
        String e = url.substring(url.lastIndexOf('/') + 1); int dot = e.lastIndexOf('.'); e = dot < 0 ? "" : e.substring(dot + 1).toLowerCase(java.util.Locale.ROOT);
        switch (e) {
            case "json": return "application/json";
            case "geojson": return "application/geo+json";
            case "webp": return "image/webp";
            case "png": return "image/png";
            case "jpg": case "jpeg": return "image/jpeg";
            default: return "application/octet-stream";
        }
    }
    private static String clean(String url) { int h = url.indexOf('#'); return h < 0 ? url : url.substring(0, h); }
    static byte[] unpack(byte[] b, int about) throws IOException {
        try (InputStream in = new GZIPInputStream(new ByteArrayInputStream(b), 16_384)) { return all(in, about, Integer.MAX_VALUE); }
    }
    private static byte[] all(InputStream in, int about, long most) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream(about); byte[] part = new byte[16_384];
        for (int n; (n = in.read(part)) >= 0;) { out.write(part, 0, n); if (out.size() > most) throw new IOException("too long"); }
        return out.toByteArray();
    }

    // ---------- loading ----------
    private void run(Region r) {
        if (r.running > 0 || closed) return;
        r.stop = false; r.why = null; r.next = 0;
        if (free.getAsLong() < r.missing() + SPARE) { end(r, WHY_FULL); return; }
        r.running = THREADS;
        for (int i = 0; i < THREADS; i++) { Thread t = new Thread(() -> work(r), "pack-" + i); t.setDaemon(true); t.setPriority(Thread.NORM_PRIORITY - 1); t.start(); }
    }
    private void work(Region r) {
        try {
            for (int n; (n = r.take()) >= 0;) {
                Job j = r.jobs.get(n);
                Got g = fetch(r, j);
                if (g == null) break; // stopped
                r.put(n, g);
                tell(r, false);
            }
        } catch (Full e) { fail(r, WHY_FULL); }
        catch (Gone e) { fail(r, WHY_GONE); }
        catch (IOException | RuntimeException e) { fail(r, WHY_FAILED); }
        finally {
            boolean last;
            synchronized (r) { last = --r.running == 0; r.notifyAll(); }
            if (last && !r.stop) finish(r);
        }
    }
    private void fail(Region r, String why) { synchronized (r) { if (r.broke == null) r.broke = why; r.notifyAll(); } }
    private void finish(Region r) {
        String broke = r.broke; r.broke = null;
        if (broke != null) { end(r, broke); return; }
        synchronized (this) {
            if (loading.get(r.id) != r || r.stop) return;
            try { if (!sound(r)) { end(r, WHY_GONE); return; } r.seal(); r = swap(r); } catch (IOException e) { end(r, WHY_FAILED); return; }
        }
        ear.pack(r.id, 1, READY, r.size, null);
    }
    /** False if the site was published anew while this region was loading. */
    private boolean sound(Region r) throws IOException {
        for (Job j : r.jobs) if (isCatalog(j.url)) {
            Kept k = r.whole(j.url);
            if (k == null || k.how == ABSENT) return false;
            byte[] b = r.bytes(k.at, (int) k.length);
            return check.fits(k.how == PACKED ? unpack(b, b.length * 4) : b, r.versions());
        }
        return true;
    }
    private void end(Region r, String why) { r.why = why; ear.pack(r.id, r.part(), BROKEN, r.size, why); }

    /** The new copy takes the place of the old one. */
    private Region swap(Region r) throws IOException {
        Region old = ready.get(r.id);
        loading.remove(r.id);
        Region now = moveIn(r);
        ready.put(r.id, now); sort();
        if (old != null) old.shut();
        wipe(new File(dir, folder(r.id) + ".old"));
        return now;
    }
    private Region moveIn(Region r) throws IOException {
        File to = new File(dir, folder(r.id)), old = new File(dir, folder(r.id) + ".old");
        r.shut(); wipe(old);
        if (to.exists() && !to.renameTo(old)) throw new IOException("move");
        if (!r.dir.renameTo(to)) { old.renameTo(to); throw new IOException("move"); }
        return Region.open(to);
    }
    private synchronized void sort() {
        List<Region> l = new ArrayList<>(ready.values());
        l.sort(Comparator.comparingLong((Region r) -> -r.saved));
        serving = l;
    }
    private void tell(Region r, boolean at) {
        long now = System.nanoTime() / 1_000_000;
        synchronized (r) { if (!at && now - r.told < 300) return; r.told = now; }
        if (!r.stop) ear.pack(r.id, r.part(), LOADING, r.size, r.why);
    }

    private static final class Full extends IOException { private static final long serialVersionUID = 1; }
    private static final class Gone extends IOException { private static final long serialVersionUID = 1; }
    private static final class Got { int how; byte[] bytes; long total; Got(int how, byte[] bytes, long total) { this.how = how; this.bytes = bytes; this.total = total; } }

    /** Null if stopped. Waits as long as there is no net at all; an answer that stays wrong ends it. */
    private Got fetch(Region r, Job j) throws IOException {
        boolean must = own.test(j.url);
        for (int failed = 0; !r.stop && !closed;) {
            boolean lost = false; long rest = (long) pause << failed;
            try {
                Got g = once(r, j);
                if (r.why != null) { r.why = null; tell(r, true); }
                return g;
            } catch (Gone e) {
                if (!must) return new Got(SKIPPED, new byte[0], 0);
                if (++failed >= 2) throw e; // a page that is just being published can be away for a moment
            } catch (Later e) { failed++; rest = Math.max(rest, e.seconds * 1000L); }
            catch (java.net.UnknownHostException | java.net.ConnectException | java.net.NoRouteToHostException e) { lost = true; }
            catch (IOException e) { failed++; }
            if (r.stop || closed) return null;
            if (lost && !must) return new Got(SKIPPED, new byte[0], 0);
            if (!lost && failed >= TRIES) { if (!must) return new Got(SKIPPED, new byte[0], 0); throw new IOException("no answer"); }
            if (lost && r.why == null) { r.why = WHY_NET; tell(r, true); }
            synchronized (net) { try { net.wait(lost ? waitForNet : Math.min(rest, 60_000)); } catch (InterruptedException e) { return null; } }
        }
        return null;
    }
    private static final class Later extends IOException { private static final long serialVersionUID = 1; final int seconds; Later(int s) { seconds = s; } }

    private Got once(Region r, Job j) throws IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(j.url).openConnection();
        r.open(c);
        try {
            c.setConnectTimeout(timeout); c.setReadTimeout(timeout); c.setInstanceFollowRedirects(false); c.setUseCaches(false);
            // Whole files may come packed and stay so on the phone: a fifth of the room. A range must be the bytes themselves.
            c.setRequestProperty("Accept-Encoding", j.whole() ? "gzip" : "identity");
            if (!j.whole()) c.setRequestProperty("Range", "bytes=" + j.from + "-" + (j.to - 1));
            int status = c.getResponseCode();
            if (status == 429 || status >= 500 || status == 403) { int s = 0; try { s = Integer.parseInt(c.getHeaderField("Retry-After")); } catch (NumberFormatException e) { /* none */ } throw new Later(s); }
            if (status == 404 && j.whole()) return own.test(j.url) ? new Got(ABSENT, new byte[0], 0) : new Got(SKIPPED, new byte[0], 0);
            if (status != 200 && status != 206) throw new Gone();
            String packing = c.getContentEncoding(); boolean packed = "gzip".equalsIgnoreCase(packing);
            if (packing != null && !packed && !packing.isEmpty() && !"identity".equalsIgnoreCase(packing)) throw new IOException("packing");
            long length = c.getContentLengthLong();
            try (InputStream in = new BufferedInputStream(c.getInputStream(), 32_768)) {
                if (j.whole()) {
                    if (status != 200) throw new IOException("part");
                    byte[] b = all(in, (int) Math.min(MOST, Math.max(length, 4096)), 40_000_000);
                    if (length >= 0 && b.length != length) throw new EOFException("short");
                    if (packed) unpack(b, b.length * 4); // whole and sound, or an error
                    return new Got(packed ? PACKED : PLAIN, b, b.length);
                }
                if (packed) throw new IOException("packed range");
                int want = (int) (j.to - j.from); long total = length;
                if (status == 206) {
                    String h = c.getHeaderField("Content-Range");
                    if (h == null || !h.startsWith("bytes " + j.from + "-" + (j.to - 1) + "/")) throw new Gone(); // the file has become shorter
                    try { total = Long.parseLong(h.substring(h.indexOf('/') + 1)); } catch (NumberFormatException e) { total = 0; }
                } else { // a server without ranges sends everything
                    for (long skip = j.from; skip > 0;) { long n = in.skip(skip); if (n <= 0) { if (in.read() < 0) throw new Gone(); n = 1; } skip -= n; }
                }
                byte[] b = new byte[want];
                for (int at = 0; at < want;) { int n = in.read(b, at, want - at); if (n < 0) throw new EOFException("short"); at += n; }
                return new Got(PLAIN, b, total);
            }
        } finally { r.shut(c); c.disconnect(); }
    }

    // ---------- one region on the disk ----------
    private static final class Kept { long from, to, at, length, total; int how; String version; }

    private static final class Region {
        File dir; String id, meta; long saved; List<Job> jobs;
        private RandomAccessFile data, index;
        private boolean[] have; private int left; private long done, about;
        /** Sorted by `from`. Filled while loading, read only when complete. */
        private final Map<String, List<Kept>> kept = new HashMap<>();
        private final List<HttpURLConnection> open = new ArrayList<>();
        volatile long size; volatile boolean stop; volatile String why, broke;
        int next, running; long told, forced;

        static Region make(File f, String id, String meta, List<Job> jobs) throws IOException {
            if (!f.mkdirs() && !f.isDirectory()) throw new IOException("folder");
            File t = new File(f, "plan.tmp");
            try (FileOutputStream raw = new FileOutputStream(t); DataOutputStream o = new DataOutputStream(new BufferedOutputStream(raw))) {
                o.writeInt(MAGIC); text(o, id); text(o, meta); o.writeLong(System.currentTimeMillis()); o.writeInt(jobs.size());
                for (Job j : jobs) { text(o, j.url); o.writeLong(j.from); o.writeLong(j.to); text(o, j.version); o.writeLong(j.about); }
                o.flush(); raw.getFD().sync();
            }
            if (!t.renameTo(new File(f, "plan.bin"))) throw new IOException("plan");
            return open(f);
        }
        static Region open(File f) throws IOException {
            Region r = new Region(); r.dir = f; r.jobs = new ArrayList<>();
            try (DataInputStream i = new DataInputStream(new BufferedInputStream(new FileInputStream(new File(f, "plan.bin"))))) {
                if (i.readInt() != MAGIC) throw new IOException("form");
                r.id = text(i); r.meta = text(i); r.saved = i.readLong();
                for (int n = i.readInt(); n > 0; n--) { Job j = new Job(text(i), i.readLong(), i.readLong(), text(i), i.readLong()); r.jobs.add(j); r.about += Math.max(1, j.about); }
            }
            r.have = new boolean[r.jobs.size()]; r.left = r.have.length;
            r.data = new RandomAccessFile(new File(f, "data.bin"), "rw"); r.index = new RandomAccessFile(new File(f, "index.bin"), "rw");
            r.read();
            return r;
        }
        private static void text(DataOutputStream o, String s) throws IOException { byte[] b = s.getBytes("UTF-8"); o.writeInt(b.length); o.write(b); }
        private static String text(DataInputStream i) throws IOException { byte[] b = new byte[i.readInt()]; i.readFully(b); return new String(b, "UTF-8"); }

        /** Takes the good lines; the first bad one and all after it are cut off, and so are bytes that no line knows. */
        private void read() throws IOException {
            byte[] all = new byte[(int) (index.length() / LINE * LINE)];
            index.seek(0); index.readFully(all);
            java.nio.ByteBuffer b = java.nio.ByteBuffer.wrap(all);
            boolean whole = new File(dir, "done").exists();
            long end = 0; int lines = 0;
            for (; b.remaining() >= LINE; lines++) {
                int start = b.position(), n = b.getInt(), how = b.get(); long at = b.getLong(), length = b.getLong(), total = b.getLong(), sum = b.getLong(), check = b.getLong();
                if (check != crc(all, start, LINE - 8) || n < 0 || n >= have.length || at != end || at + length > data.length()) break;
                // After a power cut a line can be older than its bytes; a finished region was written out before it was called so.
                if (!whole && length > 0) { byte[] d = bytes(at, (int) length); if (crc(d, 0, d.length) != sum) break; }
                end = at + length; take(n, how, at, length, total);
            }
            if (!whole) { index.setLength((long) lines * LINE); data.setLength(end); }
            size = end;
            for (List<Kept> l : kept.values()) l.sort(Comparator.comparingLong(k -> k.from));
        }
        private void take(int n, int how, long at, long length, long total) {
            if (have[n]) return;
            Job j = jobs.get(n); have[n] = true; left--; done += Math.max(1, j.about);
            if (how == SKIPPED) return;
            Kept k = new Kept(); k.from = j.from; k.to = j.to; k.at = at; k.length = length; k.total = total; k.how = how; k.version = j.version;
            kept.computeIfAbsent(j.url, u -> new ArrayList<>(1)).add(k);
        }
        synchronized void put(int n, Got g) throws IOException {
            if (stop || have[n]) return;
            long at = size;
            byte[] line = new byte[LINE]; java.nio.ByteBuffer b = java.nio.ByteBuffer.wrap(line);
            b.putInt(n).put((byte) g.how).putLong(at).putLong(g.bytes.length).putLong(g.total).putLong(crc(g.bytes, 0, g.bytes.length)); b.putLong(crc(line, 0, LINE - 8));
            long lines = index.length();
            try { data.seek(at); data.write(g.bytes); index.seek(lines); index.write(line); }
            catch (IOException e) {
                try { index.setLength(lines); data.setLength(at); } catch (IOException x) { /* cut off at the next start */ }
                throw new Full(); // the only way in which writing to one's own folder fails
            }
            size = at + g.bytes.length;
            take(n, g.how, at, g.bytes.length, g.total); notifyAll();
            long now = System.nanoTime();
            if (now - forced > 3_000_000_000L) { forced = now; try { data.getFD().sync(); } catch (IOException e) { throw new Full(); } }
        }
        synchronized void seal() throws IOException {
            data.getFD().sync(); index.getFD().sync();
            try (FileOutputStream o = new FileOutputStream(new File(dir, "done"))) { o.write(1); o.getFD().sync(); }
        }
        Map<String, String> versions() { Map<String, String> m = new HashMap<>(); for (Job j : jobs) if (!j.whole()) m.put(fileOf(j.url), j.version); return m; }
        boolean done() { return left == 0; }
        synchronized int take() {
            while (next < have.length && have[next]) next++;
            boolean last = next == have.length - 1 && isCatalog(jobs.get(next).url);
            while (last && left > 1 && !stop && broke == null) try { wait(500); } catch (InterruptedException e) { return -1; }
            return stop || broke != null || next >= have.length ? -1 : next++;
        }
        synchronized double part() { return about == 0 ? 1 : Math.min(1, (double) done / about); }
        synchronized long missing() { return Math.max(0, about - done); }

        Kept whole(String url) { List<Kept> l = kept.get(url); return l != null && l.size() == 1 && l.get(0).to < 0 ? l.get(0) : null; }
        long total(String url) { List<Kept> l = kept.get(url); return l == null ? 0 : l.get(0).total; }
        /** Exactly these bytes, also over the seam of two pieces that touch; null if one is missing or of another version. */
        byte[] range(String url, long from, long to, String version) throws IOException {
            List<Kept> l = kept.get(url);
            if (l == null || version == null) return null;
            long total = l.get(0).total;
            if (total > 0 && (to < 0 || to > total)) to = total;
            if (to <= from || to - from > 64_000_000) return null;
            int low = 0, high = l.size() - 1;
            while (low < high) { int m = (low + high + 1) >>> 1; if (l.get(m).from <= from) low = m; else high = m - 1; }
            byte[] out = null; long at = from;
            for (int i = low; i < l.size() && at < to; i++) {
                Kept k = l.get(i);
                if (k.from > at || k.to <= at || !k.version.equals(version)) return null;
                if (out == null) out = new byte[(int) (to - from)];
                int n = (int) (Math.min(to, k.to) - at);
                read(k.at + at - k.from, out, (int) (at - from), n);
                at += n;
            }
            return at >= to ? out : null;
        }
        byte[] bytes(long at, int length) throws IOException { byte[] b = new byte[length]; read(at, b, 0, length); return b; }
        /** By position, so that many threads read at the same time. */
        private void read(long at, byte[] to, int start, int length) throws IOException {
            java.nio.ByteBuffer b = java.nio.ByteBuffer.wrap(to, start, length);
            while (b.hasRemaining()) { int n = data.getChannel().read(b, at); if (n < 0) throw new EOFException(); at += n; }
        }
        Info info(String state, boolean fits) {
            Info i = new Info(); i.id = id; i.meta = meta; i.saved = saved; i.bytes = size; i.state = state; i.why = why; i.part = READY.equals(state) ? 1 : part(); i.fits = fits; return i;
        }

        void open(HttpURLConnection c) throws IOException { synchronized (open) { if (stop) throw new IOException("stopped"); open.add(c); } }
        void shut(HttpURLConnection c) { synchronized (open) { open.remove(c); } }
        /** Ends the threads. The lines that are open are cut, so this takes moments, not a time limit. */
        void halt() {
            stop = true;
            synchronized (this) { notifyAll(); }
            List<HttpURLConnection> l; synchronized (open) { l = new ArrayList<>(open); }
            Thread t = new Thread(() -> { for (HttpURLConnection c : l) try { c.disconnect(); } catch (RuntimeException e) { /* closed by itself */ } }); // not on the main thread of Android
            t.setDaemon(true); t.start();
        }
        synchronized void shut() { try { data.close(); index.close(); } catch (IOException e) { /* nothing to lose */ } }
    }

    private static long crc(byte[] b, int from, int length) { CRC32 c = new CRC32(); c.update(b, from, length); return c.getValue(); }
    private static String folder(String id) {
        StringBuilder s = new StringBuilder();
        for (char c : id.toCharArray()) s.append(c >= 'a' && c <= 'z' || c >= '0' && c <= '9' ? "" + c : "_" + Integer.toHexString(c) + "_");
        return s.length() > 100 ? s.substring(0, 100) : s.toString();
    }
    private static void wipe(File f) { File[] l = f.listFiles(); if (l != null) for (File x : l) wipe(x); f.delete(); }
}
