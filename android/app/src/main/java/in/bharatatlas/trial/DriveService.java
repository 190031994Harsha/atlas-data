package in.bharatatlas.trial;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.content.pm.ServiceInfo;
import android.location.Location;
import android.net.Uri;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.PowerManager;
import android.os.SystemClock;
import android.provider.Settings;
import android.widget.Toast;

/**
 * Keeps a drive alive with the screen off: a foreground service of type location with a quiet notice, a partial wake lock and positions once a second.
 * It ends with the drive, when the task is swiped away, ten seconds after "End" if the page does not answer, after five minutes
 * without a sign of life from the page (after one minute the page is loaded anew), and after an hour in which nothing moved.
 */
public final class DriveService extends Service {
    private static final Handler MAIN = new Handler(Looper.getMainLooper());
    private static final String END = "in.bharatatlas.trial.END", CHANNEL = "drive";
    private static final int NOTICE = 11, NOTICE_OVER = 12;
    private static final long ROUND = 15_000, LOCK = 10 * 60_000, STILL = 60 * 60_000, ANSWER = 10_000, SILENT = 60_000, DEAD = 5 * 60_000, GAP = 30_000, TELL_GAP = 5 * 60_000;
    private static final float MOVED = 150;

    private static DriveService self;
    /** The page has a drive on its screen. */
    private static volatile boolean wanted;
    private static volatile long beatAt;
    private static boolean asking;
    private static String title = "", line = "";

    private PowerManager.WakeLock lock;
    private Location anchor, before;
    private long movedAt, gapAt, lockedAt;
    private boolean reloaded, gapTold;

    // ---- from the bridge, any thread

    static void set(Context c, boolean on) {
        Context app = c.getApplicationContext();
        MAIN.post(() -> {
            if (on) {
                wanted = true;
                beatAt = SystemClock.elapsedRealtime();
                if (self != null) MAIN.removeCallbacks(self.unanswered);
                else begin(app);
            } else {
                wanted = false;
                title = line = "";
                if (self != null) self.end();
            }
        });
    }

    /** The next sign. */
    static void notice(String newTitle, String text) {
        MAIN.post(() -> {
            if (newTitle.equals(title) && text.equals(line)) return;
            title = newTitle;
            line = text;
            if (self != null) self.show();
        });
    }

    /** The page lives. */
    static void beat() { beatAt = SystemClock.elapsedRealtime(); }

    /** For a page that was loaded anew: is a drive to be continued? */
    static boolean running() { return wanted && self != null; }

    // ---- from Position, main thread

    static void positionAllowed() {
        Activity a = Bridge.activity();
        if (wanted && self == null && a != null) begin(a.getApplicationContext());
    }

    static void moved(Location l) {
        DriveService s = self;
        if (s == null) return;
        fastAt = l.hasSpeed() && l.getSpeed() > 2.5f ? SystemClock.elapsedRealtime() : 0;
        if (fastAt > 0 && hint != null) { // nothing may lie over the road while somebody drives; asked again at the next start
            AlertDialog h = hint;
            hint = null;
            s.getSharedPreferences("drive", MODE_PRIVATE).edit().remove(hintKey).apply();
            h.dismiss();
        }
        if (s.before != null && s.before.hasSpeed() && s.before.getSpeed() > 3 && (l.getElapsedRealtimeNanos() - s.before.getElapsedRealtimeNanos()) / 1_000_000 > GAP) {
            s.gapAt = SystemClock.elapsedRealtime();
            s.gapTold = false;
            s.show();
            if (Position.inFront()) s.tellGap();
        }
        s.before = l;
        if (l.getAccuracy() <= MOVED && (s.anchor == null || s.anchor.distanceTo(l) > MOVED)) { s.anchor = l; s.movedAt = SystemClock.elapsedRealtime(); }
    }

    /** A question that can wait: once, only while the vehicle stands, and gone as soon as it moves. `then` always follows. */
    static void hint(Activity a, String key, AlertDialog.Builder b, Runnable then) {
        SharedPreferences kept = a.getSharedPreferences("drive", MODE_PRIVATE);
        boolean moving = fastAt > 0 && SystemClock.elapsedRealtime() - fastAt < 10_000;
        if (moving || a.isFinishing() || kept.getBoolean(key, false)) { then.run(); return; }
        kept.edit().putBoolean(key, true).apply();
        AlertDialog d = b.create();
        d.setOnDismissListener(x -> { if (hint == d) hint = null; then.run(); });
        hint = d;
        hintKey = key;
        d.show();
    }
    private static AlertDialog hint;
    private static String hintKey = "";
    private static long fastAt;

    static void front(Activity a) { if (self != null) self.tellGap(); }

    private void tellGap() {
        if (!lately() || gapTold) return;
        gapTold = true;
        Toast.makeText(this, text(this, R.string.drive_gap), Toast.LENGTH_LONG).show();
    }
    private boolean lately() { return gapAt > 0 && SystemClock.elapsedRealtime() - gapAt < TELL_GAP; }

    // ---- beginning: position first, then the service while the app is in front, then the questions that can wait

    private static void begin(Context app) {
        // Without permission or from behind, the phone would refuse the service. The page asks for positions itself (then positionAllowed()
        // comes back here), and asks for the trip again when the app is in front.
        if (!Position.allowed(app) || !Position.inFront()) return;
        try {
            // An ordinary start is allowed in front, and has no deadline that could bring the app down.
            app.startService(new Intent(app, DriveService.class));
        } catch (IllegalStateException e) { return; }
        ask(app);
    }

    private static void ask(Context app) {
        if (asking || Bridge.activity() == null) return;
        MainActivity a = Bridge.activity();
        SharedPreferences kept = app.getSharedPreferences("drive", MODE_PRIVATE);
        asking = true;
        Runnable last = () -> {
            asking = false;
            if (!wanted || Bridge.activity() != a || a.isFinishing()) return;
            battery(a, () -> Speech.offer(a));
        };
        Runnable notices = () -> {
            if (Build.VERSION.SDK_INT < 33 || a.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED || kept.getBoolean("notices", false)) { last.run(); return; }
            kept.edit().putBoolean("notices", true).apply();
            a.ask(new String[] {Manifest.permission.POST_NOTIFICATIONS}, R.string.drive_why_notice, yes -> {
                if (self != null) self.show();
                last.run();
            });
        };
        if (Position.exact(app)) { notices.run(); return; }
        // Only a rough position (about 2 km): no turn can be shown from that.
        a.ask(new String[] {Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION}, R.string.drive_why_exact, yes -> {
            if (self != null) { Position.trip(app, true); self.show(); }
            notices.run();
        });
    }

    /** Many phones end apps in the background on their own account. Said once, with the way to the right page; no permission is asked for that. */
    private static void battery(MainActivity a, Runnable then) {
        PowerManager power = (PowerManager) a.getSystemService(POWER_SERVICE);
        if (power != null && power.isIgnoringBatteryOptimizations(a.getPackageName())) { then.run(); return; }
        hint(a, "battery", new AlertDialog.Builder(a)
            .setTitle(text(a, R.string.drive_battery_title))
            .setMessage(text(a, R.string.drive_battery_text))
            .setNegativeButton(text(a, R.string.drive_not_now), null)
            .setPositiveButton(text(a, R.string.drive_battery_open), (d, w) ->
                open(a, new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", a.getPackageName(), null)))), then);
    }

    static boolean open(Activity a, Intent i) {
        try { a.startActivity(i); return true; }
        catch (RuntimeException e) { return false; } // no such page on this phone
    }

    /** A sentence in the language of the page, which may differ from that of the phone. */
    static String text(Context c, int id) { return Page.text(c, id); }

    // ---- the service itself, all on the main thread

    @Override public IBinder onBind(Intent intent) { return null; }

    @Override public int onStartCommand(Intent intent, int flags, int id) {
        if (intent != null && END.equals(intent.getAction())) {
            if (self == null) { wanted = false; end(); return START_NOT_STICKY; }
            // The page ends the drive as if its own button had been pressed. If it is stuck, the service goes alone.
            Bridge.tell("end-trip", "{}");
            MAIN.removeCallbacks(unanswered);
            MAIN.postDelayed(unanswered, ANSWER);
            return START_NOT_STICKY;
        }
        if (self == this) return START_NOT_STICKY;
        if (!wanted || intent == null || !Position.allowed(this) || !Position.inFront()) { end(); return START_NOT_STICKY; }
        NotificationManager m = getSystemService(NotificationManager.class);
        NotificationChannel quiet = new NotificationChannel(CHANNEL, text(this, R.string.drive_channel), NotificationManager.IMPORTANCE_LOW);
        quiet.setShowBadge(false);
        m.createNotificationChannel(quiet);
        m.cancel(NOTICE_OVER);
        try {
            if (Build.VERSION.SDK_INT >= 29) startForeground(NOTICE, notification(), ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION);
            else startForeground(NOTICE, notification());
        } catch (RuntimeException e) { // went behind in this very moment
            stopSelf();
            return START_NOT_STICKY;
        }
        self = this;
        movedAt = beatAt = SystemClock.elapsedRealtime();
        PowerManager power = (PowerManager) getSystemService(POWER_SERVICE);
        lock = power.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "atlas:drive");
        lock.setReferenceCounted(false);
        round.run();
        Position.trip(this, true);
        MainActivity.trip(true);
        return START_NOT_STICKY;
    }

    /** Renews the lock (it runs out by itself after ten minutes) and looks whether the page lives and anybody still travels. */
    private final Runnable round = new Runnable() {
        @Override public void run() {
            if (self != DriveService.this) return;
            long now = SystemClock.elapsedRealtime(), silent = now - beatAt;
            if (silent > DEAD) { over(R.string.drive_lost_title, R.string.drive_lost_text); return; }
            if (now - movedAt > STILL) { over(R.string.drive_paused_title, R.string.drive_paused_text); return; }
            if (silent > SILENT && !reloaded) { reloaded = true; MainActivity.reload(); }
            if (silent < ROUND) reloaded = false;
            if (lockedAt == 0 || now - lockedAt > LOCK / 2) { lockedAt = now; lock.acquire(LOCK); show(); }
            MAIN.postDelayed(this, ROUND);
        }
    };
    private final Runnable unanswered = () -> { wanted = false; end(); };

    /** Ends alone and leaves a word. If the drive is still on the screen, it goes on when the app is opened. */
    private void over(int head, int words) {
        Notification n = new Notification.Builder(this, CHANNEL).setSmallIcon(R.drawable.ic_drive).setContentTitle(text(this, head))
            .setContentText(text(this, words)).setStyle(new Notification.BigTextStyle().bigText(text(this, words)))
            .setContentIntent(opens()).setAutoCancel(true).build();
        wanted = false;
        end();
        getSystemService(NotificationManager.class).notify(NOTICE_OVER, n);
    }

    private void end() {
        MAIN.removeCallbacks(round);
        MAIN.removeCallbacks(unanswered);
        if (self == this) {
            self = null;
            Position.trip(this, false);
            MainActivity.trip(false);
        }
        if (lock != null && lock.isHeld()) lock.release();
        stopForeground(STOP_FOREGROUND_REMOVE);
        stopSelf();
    }

    @Override public void onTaskRemoved(Intent root) { wanted = false; end(); }
    @Override public void onDestroy() { if (self == this) end(); super.onDestroy(); }

    private void show() { getSystemService(NotificationManager.class).notify(NOTICE, notification()); }

    private PendingIntent opens() {
        Intent i = getPackageManager().getLaunchIntentForPackage(getPackageName());
        if (i == null) i = new Intent(this, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        return PendingIntent.getActivity(this, 0, i, PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
    }

    private Notification notification() {
        PendingIntent end = PendingIntent.getService(this, 1, new Intent(this, DriveService.class).setAction(END), PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        Notification.Builder b = new Notification.Builder(this, CHANNEL)
            .setSmallIcon(R.drawable.ic_drive)
            .setContentTitle(title.isEmpty() ? text(this, R.string.drive_title) : title)
            .setContentText(title.isEmpty() ? text(this, R.string.drive_text) : line)
            .setCategory(Notification.CATEGORY_NAVIGATION)
            .setVisibility(Notification.VISIBILITY_PUBLIC)
            .setOngoing(true).setOnlyAlertOnce(true).setShowWhen(false)
            .setContentIntent(opens())
            .addAction(new Notification.Action.Builder(null, text(this, R.string.drive_end), end).build());
        if (Build.VERSION.SDK_INT >= 31) b.setForegroundServiceBehavior(Notification.FOREGROUND_SERVICE_IMMEDIATE);
        int trouble = !Position.exact(this) ? R.string.drive_rough : lately() ? R.string.drive_gap : saverStops() ? R.string.drive_saver : 0;
        if (trouble != 0) b.setStyle(new Notification.BigTextStyle().bigText((title.isEmpty() ? "" : line + "\n") + text(this, trouble)));
        return b.build();
    }

    /** With the battery saver on, some phones give no positions while the screen is off, whatever an app does. */
    private boolean saverStops() {
        PowerManager p = (PowerManager) getSystemService(POWER_SERVICE);
        if (p == null || !p.isPowerSaveMode() || Build.VERSION.SDK_INT < 28) return false;
        int how = p.getLocationPowerSaveMode();
        return how != PowerManager.LOCATION_MODE_NO_CHANGE && how != PowerManager.LOCATION_MODE_FOREGROUND_ONLY;
    }
}
