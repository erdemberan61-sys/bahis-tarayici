package com.erdemberan.bahistarayici;

import android.app.Activity;
import android.os.Handler;
import android.os.Looper;
import android.view.View;
import android.view.ViewGroup;
import android.webkit.CookieManager;
import android.webkit.ValueCallback;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import org.json.JSONObject;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicReference;

public class WvFetcher {
    private static WebView webView = null;
    private static String readyBase = "";
    private static final Handler mainHandler = new Handler(Looper.getMainLooper());
    private static final Object LOCK = new Object();

    private static void ensureInit(final Activity activity, final String baseUrl, final String userAgent) throws Exception {
        final boolean needLoad = !baseUrl.equals(readyBase);
        final CountDownLatch initLatch = new CountDownLatch(1);
        final AtomicReference<Exception> err = new AtomicReference<>(null);

        mainHandler.post(new Runnable() {
            @Override
            public void run() {
                try {
                    if (webView == null) {
                        webView = new WebView(activity);
                        WebSettings s = webView.getSettings();
                        s.setJavaScriptEnabled(true);
                        s.setDomStorageEnabled(true);
                        s.setDatabaseEnabled(true);
                        if (userAgent != null && !userAgent.isEmpty()) {
                            s.setUserAgentString(userAgent);
                        }
                        CookieManager cm = CookieManager.getInstance();
                        cm.setAcceptCookie(true);
                        cm.setAcceptThirdPartyCookies(webView, true);
                        webView.setWebViewClient(new WebViewClient());
                        webView.setVisibility(View.GONE);
                        activity.addContentView(webView, new ViewGroup.LayoutParams(1, 1));
                    }
                    if (needLoad) {
                        webView.loadUrl(baseUrl + "/tr/sportsbook/football");
                        readyBase = baseUrl;
                    }
                } catch (Exception e) {
                    err.set(e);
                } finally {
                    initLatch.countDown();
                }
            }
        });

        initLatch.await(10, TimeUnit.SECONDS);
        if (err.get() != null) {
            throw err.get();
        }
        if (needLoad) {
            Thread.sleep(4500);
        }
    }

    public static String fetchSync(final Activity activity, final String baseUrl, final String url, final String userAgent, final int timeoutMs) {
        synchronized (LOCK) {
            try {
                ensureInit(activity, baseUrl, userAgent);

                final String urlJson = JSONObject.quote(url);
                final String startJs =
                    "(function(){" +
                    "window.__py_res = null;" +
                    "fetch(" + urlJson + ", {credentials:'include', headers:{'X-Betr-Brand':'youwin','X-Betr-Language':'tr','Accept':'application/json, text/plain, */*'}})" +
                    ".then(function(r){ return r.text().then(function(t){ window.__py_res = JSON.stringify({status:r.status, body:t}); }); })" +
                    ".catch(function(e){ window.__py_res = JSON.stringify({status:-1, body:String(e)}); });" +
                    "})();";

                mainHandler.post(new Runnable() {
                    @Override
                    public void run() {
                        webView.evaluateJavascript(startJs, null);
                    }
                });

                long deadline = System.currentTimeMillis() + timeoutMs;
                while (System.currentTimeMillis() < deadline) {
                    Thread.sleep(350);
                    final CountDownLatch readLatch = new CountDownLatch(1);
                    final AtomicReference<String> rawRef = new AtomicReference<>("");
                    mainHandler.post(new Runnable() {
                        @Override
                        public void run() {
                            webView.evaluateJavascript("window.__py_res || ''", new ValueCallback<String>() {
                                @Override
                                public void onReceiveValue(String value) {
                                    rawRef.set(value == null ? "" : value);
                                    readLatch.countDown();
                                }
                            });
                        }
                    });
                    readLatch.await(3, TimeUnit.SECONDS);
                    String raw = rawRef.get();
                    if (raw != null && raw.length() > 2 && !"\"\"".equals(raw) && !"null".equals(raw)) {
                        String unquoted = new org.json.JSONTokener(raw).nextValue().toString();
                        if (unquoted.startsWith("{")) {
                            return unquoted;
                        }
                    }
                }
                return "{\"status\":504,\"body\":\"JAVA_WV_TIMEOUT\"}";
            } catch (Exception e) {
                return "{\"status\":500,\"body\":" + JSONObject.quote("JAVA_WV_ERR:" + e.toString()) + "}";
            }
        }
    }
}
