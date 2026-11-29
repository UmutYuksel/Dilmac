package com.dilmac.tv;

import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.graphics.drawable.StateListDrawable;
import android.net.Uri;
import android.os.Bundle;
import android.provider.Settings;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.net.Inet4Address;
import java.net.InetAddress;
import java.net.NetworkInterface;
import java.util.Collections;

/** Status screen: whether subtitles can be shown, the TV's address, a test button. Starts the service when opened.
 *  The look follows the PC app (pc/ui): deep purple, violet-to-pink accents, the logo from pc/logo.py. */
public class MainActivity extends Activity {
    private static final int BG_TOP = Color.rgb(31, 22, 48), BG_BOTTOM = Color.rgb(18, 13, 28);
    private static final int PANEL = Color.rgb(38, 29, 57), LINE = Color.rgb(53, 42, 79);
    private static final int VIOLET = Color.rgb(157, 92, 255), PINK = Color.rgb(255, 95, 162);
    private static final int DIM = Color.rgb(171, 159, 196), FAINT = Color.rgb(113, 103, 137);
    private static final int OK = Color.rgb(61, 220, 151), WARN = Color.rgb(255, 184, 77);

    private TextView state, detail;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setGravity(Gravity.CENTER);
        root.setPadding(dp(60), dp(40), dp(60), dp(40));
        root.setBackground(new GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM, new int[]{BG_TOP, BG_BOTTOM}));

        ImageView logo = new ImageView(this);
        logo.setImageResource(R.drawable.icon);
        GradientDrawable clip = new GradientDrawable();
        clip.setCornerRadius(dp(26));
        logo.setBackground(clip);
        logo.setClipToOutline(true);
        root.addView(logo, new LinearLayout.LayoutParams(dp(112), dp(112)));

        TextView title = text("Dilmaç", 34, Color.WHITE);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        title.setPadding(0, dp(18), 0, 0);
        root.addView(title);

        state = text("", 20, OK);
        state.setPadding(0, dp(14), 0, 0);
        root.addView(state);

        detail = text("", 15, DIM);
        detail.setPadding(0, dp(6), 0, dp(30));
        root.addView(detail);

        Button test = button("Deneme altyazısı göster");
        test.setOnClickListener(new View.OnClickListener() {
            @Override public void onClick(View v) { startOverlay(OverlayService.ACTION_TEST); }
        });
        root.addView(test, buttonParams());

        Button perm = button("Üstte gösterme izni");
        perm.setOnClickListener(new View.OnClickListener() {
            @Override public void onClick(View v) {
                try {
                    startActivity(new Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION,
                            Uri.parse("package:" + getPackageName())));
                } catch (Exception e) {
                    detail.setText("Bu TV'de izin ekranı yok; Dilmaç'ın kurulumu izni kendisi verir.");
                }
            }
        });
        root.addView(perm, buttonParams());

        Button home = button("Arka planda çalıştır");
        home.setOnClickListener(new View.OnClickListener() {
            @Override public void onClick(View v) { moveTaskToBack(true); }
        });
        root.addView(home, buttonParams());

        TextView version = text("Sürüm " + versionName(), 13, FAINT);
        version.setPadding(0, dp(26), 0, 0);
        root.addView(version);

        setContentView(root);
        test.requestFocus();

        if (getIntent() != null && getIntent().getBooleanExtra("test", false)) {
            startOverlay(OverlayService.ACTION_TEST);
        }
    }

    @Override
    protected void onResume() {
        super.onResume();
        startOverlay(null);
        refresh();
    }

    private void startOverlay(String action) {
        Intent i = new Intent(this, OverlayService.class);
        if (action != null) i.setAction(action);
        startForegroundService(i);
        state.postDelayed(new Runnable() { @Override public void run() { refresh(); } }, 500);
    }

    private void refresh() {
        boolean perm = Settings.canDrawOverlays(this);
        boolean ok = perm && OverlayService.running;
        state.setText(ok ? "● Hazır · altyazılar bilgisayardan gelince görünür"
                : !perm ? "● Üstte gösterme izni yok" : "● Altyazı servisi durdu");
        state.setTextColor(ok ? OK : WARN);
        String ip = localIp();
        String text = "TV adresi: " + (ip == null ? "ağ bağlantısı yok" : ip + ":" + OverlayService.PORT);
        if (!OverlayService.lastError.isEmpty()) text += "\n" + OverlayService.lastError;
        detail.setText(text);
    }

    // ---------------------------------------------------------------- look

    private int dp(float v) {
        return Math.round(TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v, getResources().getDisplayMetrics()));
    }

    private TextView text(String s, float sp, int color) {
        TextView t = new TextView(this);
        t.setText(s);
        t.setTextSize(sp);
        t.setTextColor(color);
        t.setGravity(Gravity.CENTER);
        return t;
    }

    /** A pill button: dark when idle, the violet-to-pink gradient when the remote's focus is on it. */
    private Button button(String label) {
        Button b = new Button(this);
        b.setText(label);
        b.setAllCaps(false);
        b.setTextSize(17);
        b.setTextColor(Color.WHITE);
        b.setTypeface(Typeface.DEFAULT_BOLD);
        b.setPadding(dp(28), dp(12), dp(28), dp(12));
        GradientDrawable focused = new GradientDrawable(GradientDrawable.Orientation.LEFT_RIGHT, new int[]{VIOLET, PINK});
        focused.setCornerRadius(dp(30));
        GradientDrawable idle = new GradientDrawable();
        idle.setColor(PANEL);
        idle.setStroke(dp(1), LINE);
        idle.setCornerRadius(dp(30));
        StateListDrawable bg = new StateListDrawable();
        bg.addState(new int[]{android.R.attr.state_focused}, focused);
        bg.addState(new int[]{android.R.attr.state_pressed}, focused);
        bg.addState(new int[]{}, idle);
        b.setBackground(bg);
        b.setStateListAnimator(null);
        return b;
    }

    private LinearLayout.LayoutParams buttonParams() {
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(dp(360), LinearLayout.LayoutParams.WRAP_CONTENT);
        p.topMargin = dp(10);
        return p;
    }

    private String versionName() {
        try {
            return getPackageManager().getPackageInfo(getPackageName(), 0).versionName;
        } catch (Exception e) {
            return "";
        }
    }

    private static String localIp() {
        try {
            for (NetworkInterface ni : Collections.list(NetworkInterface.getNetworkInterfaces())) {
                if (!ni.isUp() || ni.isLoopback()) continue;
                for (InetAddress a : Collections.list(ni.getInetAddresses())) {
                    if (a instanceof Inet4Address && !a.isLoopbackAddress()) return a.getHostAddress();
                }
            }
        } catch (Exception ignored) { }
        return null;
    }
}
