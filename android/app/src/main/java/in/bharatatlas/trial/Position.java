package in.bharatatlas.trial;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.app.Application;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.location.Location;
import android.location.LocationListener;
import android.location.LocationManager;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.Looper;
import android.os.SystemClock;
import android.provider.Settings;

import java.util.HashSet;
import java.util.Locale;
import java.util.Set;

/**
 * Positions of the phone's own LocationManager, without Google Play services. They go to the page and nowhere else, and into no log.
 * Listens only while the page wants positions and the app is in front, or while a trip runs. Everything here runs on a thread of its own: the main thread
 * waits for the drawing of the map, and on a slow phone the positions would wait with it.
 */
final class Position {
    private static final Handler MAIN = new Handler(Looper.getMainLooper()), OWN = own();
    private static Handler own() { HandlerThread t = new HandlerThread("position"); t.start(); return new Handler(t.getLooper()); }
    private static final long TUNNEL = 180_000, KNOWN = 120_000;

    /** The page wants positions; `high`: exact ones. */
    private static boolean wanted, high;
    /** DriveService holds the trip. */
    private static boolean trip;
    private static boolean front, followsActivities, asking;
    private static volatile boolean saidOff;
    private static LocationManager manager;
    private static volatile String mode = "";

    /** The last position handed on, and the last one of the satellites. */
    private static Location last, satellite;

    /** The newest position as the page gets it, with a running number. The page may fetch it itself (`Bridge.where`) when the message about it is late. */
    private static volatile String news = "";
    private static volatile Location newsOf;
    private static String told = ""; // main thread
    private static int number;

    private Position() {}

    static boolean allowed(Context c) {
        return exact(c) || c.checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED;
    }
    /** Since Android 12 people may give a rough position only. */
    static boolean exact(Context c) {
        return c.checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED;
    }

    /** As the window says it: also before anybody has asked for a position. */
    static boolean inFront() { return Page.front; }

    static void watch(Context c, boolean exactly) {
        Context app = c.getApplicationContext();
        OWN.post(() -> {
            follow(app);
            wanted = true;
            high = exactly;
            if (allowed(app)) { begin(app); return; }
            Activity a = Bridge.activity();
            if (asking) return;
            if (!(a instanceof MainActivity)) { Bridge.tell("position-error", "{\"code\":1}"); return; }
            asking = true;
            MAIN.post(() -> ((MainActivity) a).ask(new String[] {Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION}, R.string.drive_why_position, yes -> OWN.post(() -> {
                asking = false;
                // "yes" may mean all of them; a rough position alone is a position too.
                if (allowed(app)) { if (wanted) begin(app); MAIN.post(DriveService::positionAllowed); }
                else { wanted = false; Bridge.tell("position-error", "{\"code\":1}"); }
            })));
        });
    }

    static void unwatch(Context c) {
        Context app = c.getApplicationContext();
        OWN.post(() -> { wanted = false; listen(app); });
    }

    /** Called by DriveService. */
    static void trip(Context c, boolean on) {
        Context app = c.getApplicationContext();
        OWN.post(() -> { follow(app); trip = on; listen(app); });
    }

    private static void begin(Context app) {
        Bridge.tell("position-on", "{}");
        listen(app);
        // Somebody new asks: what is known already goes out again; the page looks at its age.
        if (last != null && age(last) < KNOWN) send(last);
        checkSwitch(app);
    }

    /** Brings the listeners into the state that is needed now. */
    private static void listen(Context app) {
        if (manager == null) manager = (LocationManager) app.getSystemService(Context.LOCATION_SERVICE);
        if (manager == null) return;
        String next = !allowed(app) || !(trip || wanted && front) ? "" : trip ? "trip" : high ? "high" : "low";
        if (!next.isEmpty() && exact(app)) next += "+";
        if (next.equals(mode)) return;
        mode = next;
        manager.removeUpdates(EAR);
        if (next.isEmpty()) return;
        Set<String> there = new HashSet<>(manager.getAllProviders());
        boolean low = next.startsWith("low");
        long pace = trip ? 1_000 : low ? 10_000 : 2_000;
        boolean network = there.contains(LocationManager.NETWORK_PROVIDER);
        // "fused" is a provider of the system itself since Android 12.
        boolean fused = Build.VERSION.SDK_INT >= 31 && there.contains(LocationManager.FUSED_PROVIDER);
        if (network) request(LocationManager.NETWORK_PROVIDER, Math.max(pace, 5_000));
        if (fused) request(LocationManager.FUSED_PROVIDER, pace);
        if (there.contains(LocationManager.GPS_PROVIDER) && exact(app) && (!low || !network && !fused)) request(LocationManager.GPS_PROVIDER, pace);
        // The last known places, newest first, for a quick beginning.
        Location best = null;
        for (String p : new String[] {LocationManager.GPS_PROVIDER, LocationManager.NETWORK_PROVIDER, Build.VERSION.SDK_INT >= 31 ? LocationManager.FUSED_PROVIDER : LocationManager.PASSIVE_PROVIDER}) {
            try {
                Location l = there.contains(p) ? manager.getLastKnownLocation(p) : null;
                if (l != null && age(l) < KNOWN && (best == null || l.getElapsedRealtimeNanos() > best.getElapsedRealtimeNanos())) best = l;
            } catch (SecurityException | IllegalArgumentException e) { /* not for us */ }
        }
        if (best != null) EAR.onLocationChanged(best);
    }

    private static void request(String provider, long pace) {
        try { manager.requestLocationUpdates(provider, pace, 0f, EAR, OWN.getLooper()); }
        catch (SecurityException | IllegalArgumentException e) { /* taken away in this moment, or not on this phone */ }
    }

    // All methods written out: before Android 11 they had no body of their own in the system.
    private static final LocationListener EAR = new LocationListener() {
        @Override public void onLocationChanged(Location l) {
            long age = age(l);
            if (!l.hasAccuracy() || age > KNOWN) return;
            boolean sat = LocationManager.GPS_PROVIDER.equals(l.getProvider());
            if (last != null && l.getElapsedRealtimeNanos() <= last.getElapsedRealtimeNanos()) {
                // The mixed provider often hands on the same satellite position first: then this one says where it came from.
                if (sat && l.getElapsedRealtimeNanos() == last.getElapsedRealtimeNanos()) satellite = l;
                return;
            }
            if (last != null && !better(sat, l.getAccuracy(), last.getAccuracy(), between(last, l), satellite == null ? Long.MAX_VALUE : between(satellite, l), trip)) return;
            last = l;
            if (sat) satellite = l;
            saidOff = false;
            send(l);
            MAIN.post(() -> DriveService.moved(l));
        }
        @Override public void onProviderEnabled(String provider) { saidOff = false; }
        @Override public void onProviderDisabled(String provider) {
            Activity a = Bridge.activity();
            if (a != null && front) checkSwitch(a.getApplicationContext());
        }
        @Override public void onStatusChanged(String provider, int status, Bundle extras) {}
    };

    /**
     * May a new position take the place of the last one? `since`: milliseconds after the last one, `sinceSatellite`: after the last one of the satellites.
     * A rough place of the network never pushes away a good fresh one. In a tunnel the page reckons on by itself for three minutes; a rough place would only disturb it.
     */
    static boolean better(boolean fromSatellite, float accuracy, float before, long since, long sinceSatellite, boolean onTrip) {
        if (fromSatellite) return accuracy <= 100 || accuracy <= before || since > 5_000;
        if (sinceSatellite < 4_000) return false;
        if (onTrip && sinceSatellite < TUNNEL) return accuracy <= 50;
        return accuracy <= before * 1.2f || accuracy < before + since / 1000f * 15f;
    }

    private static long between(Location a, Location b) { return (b.getElapsedRealtimeNanos() - a.getElapsedRealtimeNanos()) / 1_000_000; }
    /** Milliseconds, by the clock that nobody sets. */
    private static long age(Location l) {
        long at = l.getElapsedRealtimeNanos();
        return at <= 0 ? 0 : Math.max(0, (SystemClock.elapsedRealtimeNanos() - at) / 1_000_000);
    }

    private static void send(Location l) {
        // The clock of the page is the clock of the phone; satellites have another one, and invented positions carry any time.
        long time = System.currentTimeMillis() - age(l);
        Float speed = l.hasSpeed() ? l.getSpeed() : null;
        // Somebody who stands has no direction; the phone would give the last one or noise.
        // Exactly 0 is what chips and players give that know no direction, some with an accuracy beside it (seen in the emulator). A true 0 is rare,
        // and without a direction the page takes it from the movement.
        boolean sure = l.getBearing() != 0f && (!l.hasBearingAccuracy() || l.getBearingAccuracyDegrees() < 60);
        Float heading = l.hasBearing() && speed != null && speed > 1f && sure ? l.getBearing() : null;
        String now = String.format(Locale.ROOT, "{\"n\":%d,\"lat\":%.7f,\"lon\":%.7f,\"accuracy\":%.1f,\"speed\":%s,\"heading\":%s,\"altitude\":%s,\"time\":%d}",
            ++number, l.getLatitude(), l.getLongitude(), l.getAccuracy(), number(speed), number(heading), number(l.hasAltitude() ? (float) l.getAltitude() : null), time);
        newsOf = l;
        news = now;
        // Messages that piled up while the main thread was busy become one: the newest.
        MAIN.post(() -> { String n = news; if (n == told) return; told = n; Bridge.tell("position", n); });
    }
    /** The newest position while somebody wants one, otherwise nothing. Any thread, at once. */
    static String where() { Location l = newsOf; return mode.isEmpty() || l == null || age(l) > KNOWN ? "" : news; }
    private static String number(Float f) { return f == null || f.isNaN() || f.isInfinite() ? "null" : String.format(Locale.ROOT, "%.2f", f); }

    /** Location switched off in the phone: say so, and offer the page where it is switched on. Once, until it was on again. */
    private static void checkSwitch(Context app) {
        if (manager == null || on()) return;
        Bridge.tell("position-error", "{\"code\":2}");
        Activity a = Bridge.activity();
        if (saidOff || a == null || a.isFinishing()) return;
        saidOff = true;
        MAIN.post(() -> { if (!a.isFinishing()) askSwitch(a); });
    }
    private static void askSwitch(Activity a) {
        new AlertDialog.Builder(a)
            .setTitle(DriveService.text(a, R.string.drive_off_title))
            .setMessage(DriveService.text(a, R.string.drive_off_text))
            .setNegativeButton(DriveService.text(a, R.string.drive_not_now), null)
            .setPositiveButton(DriveService.text(a, R.string.drive_settings), (d, w) -> DriveService.open(a, new Intent(Settings.ACTION_LOCATION_SOURCE_SETTINGS)))
            .show();
    }
    private static boolean on() {
        if (Build.VERSION.SDK_INT >= 28) return manager.isLocationEnabled();
        return manager.isProviderEnabled(LocationManager.GPS_PROVIDER) || manager.isProviderEnabled(LocationManager.NETWORK_PROVIDER);
    }

    /** Learns when the app goes behind and comes back, without a word from MainActivity. */
    private static void follow(Context app) {
        if (followsActivities || !(app instanceof Application)) return;
        followsActivities = true;
        front = Page.front;
        ((Application) app).registerActivityLifecycleCallbacks(new Application.ActivityLifecycleCallbacks() {
            @Override public void onActivityStarted(Activity a) { OWN.post(() -> { front = true; listen(app); }); DriveService.front(a); }
            @Override public void onActivityStopped(Activity a) { OWN.post(() -> { front = false; listen(app); }); }
            @Override public void onActivityDestroyed(Activity a) {}
            @Override public void onActivityCreated(Activity a, Bundle b) {}
            @Override public void onActivityResumed(Activity a) {}
            @Override public void onActivityPaused(Activity a) {}
            @Override public void onActivitySaveInstanceState(Activity a, Bundle b) {}
        });
    }
}
