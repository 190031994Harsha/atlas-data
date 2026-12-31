package in.bharatatlas.trial;

import android.content.ClipData;
import android.content.ContentProvider;
import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Context;
import android.content.Intent;
import android.database.Cursor;
import android.database.MatrixCursor;
import android.net.Uri;
import android.os.Build;
import android.os.Environment;
import android.os.ParcelFileDescriptor;
import android.provider.MediaStore;
import android.provider.OpenableColumns;
import android.util.Base64;
import android.widget.Toast;

import java.io.File;
import java.io.FileNotFoundException;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.util.List;
import java.util.UUID;

/** Files that leave the app: shared, saved, or a photo coming from the camera app. As a provider it lends exactly these files to exactly the app that was chosen. */
public final class Files extends ContentProvider {
    private static final String AUTHORITY = BuildConfig.APPLICATION_ID + ".files";

    private static File room(Context c) { return new File(c.getCacheDir(), "out"); }

    /** Empty strings mean absent. Called on a thread of the WebView, so the large text is turned into bytes beside the page. */
    static void share(Context c, String title, String text, String url, String name, String mime, String base64) {
        Uri file = null;
        if (!base64.isEmpty()) {
            try { file = put(c, name, base64); } catch (IOException | IllegalArgumentException e) { say(c, R.string.not_saved); return; }
        }
        String words = text.isEmpty() ? url : url.isEmpty() ? text : text + "\n" + url;
        send(title, words, file, mime);
    }

    private static void send(String title, String words, Uri file, String mime) {
        Intent i = new Intent(Intent.ACTION_SEND).setType(file == null ? "text/plain" : kind(mime));
        if (!title.isEmpty()) i.putExtra(Intent.EXTRA_TITLE, title).putExtra(Intent.EXTRA_SUBJECT, title);
        if (!words.isEmpty()) i.putExtra(Intent.EXTRA_TEXT, words);
        if (file != null) {
            i.putExtra(Intent.EXTRA_STREAM, file).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
            i.setClipData(ClipData.newRawUri(null, file)); // the permission travels with it through the choice of the app
        }
        Bridge.MAIN.post(() -> { if (Bridge.activity() != null) Bridge.activity().start(Intent.createChooser(i, null)); });
    }

    static void save(Context c, String name, String mime, String base64) {
        try {
            if (Build.VERSION.SDK_INT < 29) {
                // Before Android 10 the common folder needs a permission for all files: the file goes into the folder of the app and to wherever the person wants it.
                File folder = c.getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS);
                if (folder != null) write(new FileOutputStream(new File(folder, clean(name))), base64);
                send("", "", put(c, name, base64), mime);
                return;
            }
            ContentResolver to = c.getContentResolver();
            ContentValues v = new ContentValues();
            v.put(MediaStore.MediaColumns.DISPLAY_NAME, clean(name));
            v.put(MediaStore.MediaColumns.MIME_TYPE, kind(mime));
            v.put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS);
            v.put(MediaStore.MediaColumns.IS_PENDING, 1);
            Uri at = to.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, v);
            if (at == null) throw new IOException("no place");
            try {
                write(to.openOutputStream(at), base64);
                v.clear();
                v.put(MediaStore.MediaColumns.IS_PENDING, 0);
                to.update(at, v, null, null);
            } catch (IOException | RuntimeException e) {
                to.delete(at, null, null); // no half file stays behind
                throw e;
            }
            say(c, R.string.saved);
            MainActivity.probe("saved");
        } catch (IOException | RuntimeException e) { say(c, R.string.not_saved); }
    }

    /** An empty file for the camera app. */
    static Uri photo(Context c) { return at(new File(folder(c), "photo.jpg")); }
    static boolean filled(Context c, Uri photo) { File f = file(c, photo); return f != null && f.length() > 0; }

    /** What was shared yesterday is not needed any more. */
    static void tidy(Context c) {
        File[] folders = room(c).listFiles();
        if (folders == null) return;
        for (File folder : folders) {
            if (System.currentTimeMillis() - folder.lastModified() < 86_400_000L) continue;
            File[] files = folder.listFiles();
            if (files != null) for (File f : files) f.delete();
            folder.delete();
        }
    }

    private static File folder(Context c) {
        File f = new File(room(c), UUID.randomUUID().toString());
        f.mkdirs();
        return f;
    }
    private static Uri put(Context c, String name, String base64) throws IOException {
        File f = new File(folder(c), clean(name));
        write(new FileOutputStream(f), base64);
        return at(f);
    }
    private static Uri at(File f) {
        return new Uri.Builder().scheme("content").authority(AUTHORITY).appendPath(f.getParentFile().getName()).appendPath(f.getName()).build();
    }
    private static File file(Context c, Uri u) {
        List<String> p = u.getPathSegments();
        if (p.size() != 2 || !p.get(0).matches("[0-9a-f-]{36}") || !p.get(1).equals(clean(p.get(1)))) return null;
        return new File(new File(room(c), p.get(0)), p.get(1));
    }
    private static void write(OutputStream to, String base64) throws IOException {
        if (to == null) throw new IOException("no place");
        try (OutputStream o = to) {
            byte[] b = Base64.decode(base64, Base64.DEFAULT); // skips what is not base64: "!" from the page (it could not read the file) becomes nothing
            if (b.length == 0) throw new IOException("empty");
            o.write(b);
        }
    }
    /** Letters of every script stay, everything that means something in a path goes. */
    static String clean(String name) {
        String n = name.replaceAll("[^\\p{L}\\p{M}\\p{N}._ -]+", "-").replaceAll("^[. ]+", "");
        if (n.length() > 80) n = n.substring(n.length() - 80).replaceAll("^[. ]+", "");
        return n.isEmpty() ? "atlas" : n;
    }
    private static String kind(String mime) {
        String m = mime.split(";")[0].trim();
        return m.matches("[\\w.+-]+/[\\w.+-]+") ? m : "application/octet-stream";
    }
    private static void say(Context c, int text) {
        Bridge.MAIN.post(() -> Toast.makeText(c, Page.text(c, text), Toast.LENGTH_LONG).show());
    }

    // ---- the provider ----
    @Override public boolean onCreate() { return true; }
    @Override public ParcelFileDescriptor openFile(Uri uri, String mode) throws FileNotFoundException {
        File f = file(getContext(), uri);
        if (f == null) throw new FileNotFoundException();
        return ParcelFileDescriptor.open(f, ParcelFileDescriptor.parseMode(mode));
    }
    @Override public String getType(Uri uri) { return Site.kind(String.valueOf(uri.getLastPathSegment())); }
    @Override public Cursor query(Uri uri, String[] columns, String where, String[] with, String order) {
        File f = file(getContext(), uri);
        String[] all = columns != null ? columns : new String[] {OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE};
        MatrixCursor c = new MatrixCursor(all, 1);
        if (f == null || !f.exists()) return c;
        Object[] row = new Object[all.length];
        for (int i = 0; i < all.length; i++) row[i] = OpenableColumns.DISPLAY_NAME.equals(all[i]) ? f.getName() : OpenableColumns.SIZE.equals(all[i]) ? (Object) f.length() : null;
        c.addRow(row);
        return c;
    }
    @Override public Uri insert(Uri uri, ContentValues v) { return null; }
    @Override public int delete(Uri uri, String where, String[] with) { return 0; }
    @Override public int update(Uri uri, ContentValues v, String where, String[] with) { return 0; }
}
