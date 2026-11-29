package main

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"net/url"
	"os"
	"regexp"
	"strings"
	"testing"
	"time"
)

type testSite struct {
	h   *hub
	w   *web
	mux http.Handler
	ip  string // the sender Caddy reports in X-Echte-IP
}

// tailnetIP is a sender from the tailnet, the only one the admin answers.
const tailnetIP = "100.101.102.103"

func newTestSite(t *testing.T) *testSite {
	t.Helper()
	h := testHub(t)
	hash, err := hashPassword("ein langes Passwort")
	if err != nil {
		t.Fatal(err)
	}
	a, err := newAuth(map[string]string{"sascha": hash}, make([]byte, 32), t.Logf)
	if err != nil {
		t.Fatal(err)
	}
	st := newStats(h.dir, t.Logf)
	w, err := newWeb(h, a, st)
	if err != nil {
		t.Fatal(err)
	}
	return &testSite{h: h, w: w, mux: w.routes(), ip: "203.0.113.7"}
}

func (s *testSite) do(method, path string, form url.Values, cookie *http.Cookie, header map[string]string) *httptest.ResponseRecorder {
	var req *http.Request
	if form != nil {
		req = httptest.NewRequest(method, "https://cs.example.org"+path, strings.NewReader(form.Encode()))
		req.Header.Set("Content-Type", "application/x-www-form-urlencoded")
	} else {
		req = httptest.NewRequest(method, "https://cs.example.org"+path, nil)
	}
	req.Header.Set("X-Echte-IP", s.ip)
	for k, v := range header {
		req.Header.Set(k, v)
	}
	if cookie != nil {
		req.AddCookie(cookie)
	}
	rec := httptest.NewRecorder()
	s.mux.ServeHTTP(rec, req)
	return rec
}

func (s *testSite) login(t *testing.T) *http.Cookie {
	t.Helper()
	rec := s.do("POST", "/admin/anmelden", url.Values{"benutzer": {"Sascha"}, "passwort": {"ein langes Passwort"}}, nil,
		map[string]string{"Sec-Fetch-Site": "same-origin"})
	if rec.Code != http.StatusSeeOther {
		t.Fatalf("login: %d %s", rec.Code, rec.Body)
	}
	for _, c := range rec.Result().Cookies() {
		if c.Name == cookieName && c.Secure && c.HttpOnly {
			return c
		}
	}
	t.Fatal("no session cookie")
	return nil
}

var csrfField = regexp.MustCompile(`name="csrf" value="([^"]+)"`)

func TestFeedAndPublicPage(t *testing.T) {
	s := newTestSite(t)
	up := newUpstream(t, "Quelle")
	a := up.archive(100)
	up.set(entryJSON("dev.test.pkg", "1.0.0", "s", a))
	mustAdd(t, s.h, up.url())
	s.h.refresh(context.Background())

	for _, path := range []string{"/", "/index.json"} {
		rec := s.do("GET", path, nil, nil, map[string]string{"User-Agent": "Go-http-client/2.0"})
		if rec.Code != 200 || !strings.HasPrefix(rec.Header().Get("Content-Type"), "application/json") {
			t.Fatalf("%s: %d %s", path, rec.Code, rec.Header().Get("Content-Type"))
		}
		if _, ok := publishedEntries(t, rec.Body.Bytes())["dev.test.pkg"]; !ok {
			t.Fatalf("%s: package missing", path)
		}
		etag := rec.Header().Get("ETag")
		if again := s.do("GET", path, nil, nil, map[string]string{"If-None-Match": etag, "User-Agent": "Go-http-client/2.0"}); again.Code != http.StatusNotModified {
			t.Fatalf("%s: revalidation gave %d", path, again.Code)
		}
	}
	page := s.do("GET", "/", nil, nil, map[string]string{"Accept": "text/html,application/xhtml+xml", "User-Agent": "Mozilla/5.0"})
	body := page.Body.String()
	if page.Code != 200 || !strings.Contains(body, "Titel dev.test.pkg") || !strings.Contains(body, "https://cs.example.org/index.json") {
		t.Fatalf("public page: %d\n%s", page.Code, body)
	}
	if strings.Contains(body, `href="/admin`) {
		t.Fatal("the public page links the admin")
	}
	if !strings.Contains(page.Header().Get("Content-Security-Policy"), "default-src 'none'") {
		t.Fatal("public page without CSP")
	}
	arc := s.do("GET", "/pool/"+sha(a), nil, nil, nil)
	if arc.Code != 200 || arc.Body.Len() != len(a) {
		t.Fatalf("archive: %d %d", arc.Code, arc.Body.Len())
	}
	if s.do("GET", "/pool/../state.json", nil, nil, nil).Code == 200 || s.do("GET", "/pool/abc", nil, nil, nil).Code != 404 {
		t.Fatal("pool serves more than archives")
	}
	day := s.w.stats.days(1)[0]
	if day.Fetches != 4 || day.Clients["Go-http-client/2.0"] != 4 || day.Downloads["dev.test.pkg 1.0.0"] != 1 || day.Views != 1 {
		t.Fatalf("counts: %+v", day.dayStats)
	}
	if b, _ := json.Marshal(s.w.stats.data); strings.Contains(string(b), "203.0.113") {
		t.Fatal("an address reached the statistics file")
	}
}

func TestAdminNeedsLoginAndSameOriginForms(t *testing.T) {
	s := newTestSite(t)
	s.ip = tailnetIP
	if rec := s.do("GET", "/admin", nil, nil, nil); rec.Code != http.StatusSeeOther ||
		rec.Header().Get("Location") != "/admin/anmelden" {
		t.Fatalf("admin without login: %d %s", rec.Code, rec.Header().Get("Location"))
	}
	if rec := s.do("POST", "/admin/anmelden", url.Values{"benutzer": {"sascha"}, "passwort": {"falsch falsch falsch"}}, nil,
		map[string]string{"Sec-Fetch-Site": "same-origin"}); rec.Code != http.StatusUnauthorized {
		t.Fatalf("wrong password: %d", rec.Code)
	}
	if rec := s.do("POST", "/admin/anmelden", url.Values{"benutzer": {"sascha"}, "passwort": {"ein langes Passwort"}}, nil,
		map[string]string{"Sec-Fetch-Site": "cross-site"}); rec.Code != http.StatusBadRequest {
		t.Fatalf("cross-site login: %d", rec.Code)
	}
	c := s.login(t)
	page := s.do("GET", "/admin", nil, c, nil)
	m := csrfField.FindStringSubmatch(page.Body.String())
	if page.Code != 200 || m == nil {
		t.Fatalf("admin page: %d", page.Code)
	}
	up := newUpstream(t, "Neu")
	up.set(entryJSON("dev.test.new", "1.0.0", "s", up.archive(10)))
	if rec := s.do("POST", "/admin/quellen", url.Values{"url": {up.url()}}, c,
		map[string]string{"Sec-Fetch-Site": "same-origin"}); rec.Code != http.StatusForbidden {
		t.Fatalf("form without csrf: %d", rec.Code)
	}
	if rec := s.do("POST", "/admin/quellen", url.Values{"url": {up.url()}, "csrf": {m[1]}}, c,
		map[string]string{"Sec-Fetch-Site": "same-site"}); rec.Code != http.StatusForbidden {
		t.Fatalf("form from another site: %d", rec.Code)
	}
	if rec := s.do("POST", "/admin/quellen", url.Values{"url": {up.url()}, "csrf": {m[1]}}, c,
		map[string]string{"Sec-Fetch-Site": "same-origin"}); rec.Code != http.StatusSeeOther {
		t.Fatalf("add source: %d %s", rec.Code, rec.Body)
	}
	if len(s.h.st.Sources) != 1 {
		t.Fatal("source not added")
	}
	bad := s.do("POST", "/admin/quellen", url.Values{"url": {up.srv.URL + "/nix"}, "csrf": {m[1]}}, c,
		map[string]string{"Sec-Fetch-Site": "same-origin"})
	if bad.Code != http.StatusUnprocessableEntity || !strings.Contains(bad.Body.String(), "kein lesbares Repository") {
		t.Fatalf("bad source: %d", bad.Code)
	}
	s.h.refresh(context.Background())
	for _, path := range []string{"/admin", "/admin/statistik", "/admin/zustand"} {
		if rec := s.do("GET", path, nil, c, nil); rec.Code != 200 {
			t.Fatalf("%s: %d\n%s", path, rec.Code, rec.Body)
		}
	}
	out := s.do("POST", "/admin/abmelden", url.Values{"csrf": {m[1]}}, c, map[string]string{"Sec-Fetch-Site": "same-origin"})
	if out.Code != http.StatusSeeOther || !strings.Contains(out.Header().Get("Set-Cookie"), "Max-Age=0") {
		t.Fatalf("logout: %d %s", out.Code, out.Header().Get("Set-Cookie"))
	}
}

func TestLoginLimiter(t *testing.T) {
	s := newTestSite(t)
	s.ip = tailnetIP
	for i := range maxFails {
		rec := s.do("POST", "/admin/anmelden", url.Values{"benutzer": {"sascha"}, "passwort": {"nein"}}, nil, nil)
		if rec.Code != http.StatusUnauthorized {
			t.Fatalf("attempt %d: %d", i, rec.Code)
		}
	}
	rec := s.do("POST", "/admin/anmelden", url.Values{"benutzer": {"sascha"}, "passwort": {"ein langes Passwort"}}, nil, nil)
	if rec.Code != http.StatusTooManyRequests || rec.Header().Get("Retry-After") == "" {
		t.Fatalf("sixth attempt: %d", rec.Code)
	}
}

func TestTokens(t *testing.T) {
	hash, _ := hashPassword("ein langes Passwort")
	a, _ := newAuth(map[string]string{"sascha": hash}, make([]byte, 32), t.Logf)
	tok := a.token("sascha", time.Hour)
	if a.tokenUser(tok) != "sascha" {
		t.Fatal("fresh token refused")
	}
	if a.tokenUser(tok[:len(tok)-2]+"AA") != "" {
		t.Fatal("forged signature accepted")
	}
	now := time.Now()
	a.now = func() time.Time { return now.Add(2 * time.Hour) }
	if a.tokenUser(tok) != "" {
		t.Fatal("expired token accepted")
	}
	a.now = time.Now
	other, _ := hashPassword("ein anderes Passwort")
	a.users["sascha"] = other
	if a.tokenUser(tok) != "" {
		t.Fatal("token survived a password change")
	}
	if !checkPassword(other, "ein anderes Passwort") || checkPassword(other, "ein anderes passwort") {
		t.Fatal("password check")
	}
}

func TestNiceTop(t *testing.T) {
	for in, want := range map[int]int{0: 4, 3: 4, 5: 8, 9: 20, 21: 40, 41: 80, 81: 200, 450: 800} {
		if got := niceTop(in); got != want {
			t.Errorf("niceTop(%d) = %d, want %d", in, got, want)
		}
	}
}

func TestAdminOnlyFromTailnet(t *testing.T) {
	s := newTestSite(t)
	// Senders outside the tailnet, and no X-Echte-IP at all, where the
	// connection's own address counts.
	for _, ip := range []string{"203.0.113.7", "2001:db8::1", "100.63.255.255", "100.128.0.1", "fd7a:115c:a1e1::1", ""} {
		s.ip = ip
		for _, path := range []string{"/admin", "/admin/", "/admin/anmelden", "/admin/statistik", "/admin/zustand"} {
			if rec := s.do("GET", path, nil, nil, nil); rec.Code != http.StatusNotFound {
				t.Fatalf("%s from %q: %d", path, ip, rec.Code)
			}
		}
		rec := s.do("POST", "/admin/anmelden", url.Values{"benutzer": {"sascha"}, "passwort": {"ein langes Passwort"}}, nil,
			map[string]string{"Sec-Fetch-Site": "same-origin"})
		if rec.Code != http.StatusNotFound || rec.Header().Get("Set-Cookie") != "" {
			t.Fatalf("login from %q: %d", ip, rec.Code)
		}
	}
	for _, ip := range []string{"100.64.0.1", "100.127.255.254", "fd7a:115c:a1e0::b229:5605", "::ffff:100.90.208.47"} {
		s.ip = ip
		if rec := s.do("GET", "/admin", nil, nil, nil); rec.Code != http.StatusSeeOther {
			t.Fatalf("/admin from %s: %d", ip, rec.Code)
		}
	}
}

func TestPublicPageLanguage(t *testing.T) {
	s := newTestSite(t)
	up := newUpstream(t, "Upstream")
	const summary = "Warns <b>early</b> & often."
	up.set(entryJSON("dev.test.pkg", "1.0.0", summary, up.archive(100)))
	src := mustAdd(t, s.h, up.url())
	s.h.refresh(context.Background())
	up.set(entryJSON("dev.test.pkg", "1.1.0", summary, up.archive(101)))
	s.h.refresh(context.Background())

	page := func(acceptLanguage string, c *http.Cookie) string {
		t.Helper()
		rec := s.do("GET", "/", nil, c, map[string]string{"Accept": "text/html", "Accept-Language": acceptLanguage})
		if rec.Code != 200 || !strings.Contains(rec.Header().Get("Vary"), "Accept-Language") {
			t.Fatalf("page: %d, Vary %q", rec.Code, rec.Header().Get("Vary"))
		}
		return rec.Body.String()
	}
	german := []string{"Kopieren", "Pakete", "Quelle", "Zuletzt", "zuletzt", "Noch keine", "zurückgezogen", "geändert",
		"Geändert", "bündelt", "Sprache", "vor ", "gerade eben", "Rechte", "Lizenz", "Keine Beschreibung"}
	english := func(body string, want ...string) {
		t.Helper()
		if !strings.Contains(body, `<html lang="en">`) {
			t.Fatalf("not English:\n%s", body)
		}
		for _, w := range german {
			if strings.Contains(body, w) {
				t.Errorf("German %q on the English page", w)
			}
		}
		for _, w := range want {
			if !strings.Contains(body, w) {
				t.Errorf("English page lacks %q", w)
			}
		}
	}
	english(page("en-US,en;q=0.9", nil), "Copy", `data-done="Copied"`, "Recent changes", "1.0.0 new in the feed",
		"1.0.0 → 1.1.0", "1 package ·", "last changed just now", "Sources", `aria-label="Language"`,
		`<p class="pkg-desc">Warns &lt;b&gt;early&lt;/b&gt; &amp; often.</p>`, "<dt>License</dt><dd>MIT</dd>",
		`data-label="Source"`)
	body := page("de-DE,de;q=0.9,en;q=0.8", nil)
	for _, w := range []string{`<html lang="de">`, "Kopieren", `data-done="Kopiert"`, "Zuletzt geändert", "1.0.0 neu im Feed",
		"1 Paket ·", "zuletzt geändert gerade eben", "<dt>Lizenz</dt><dd>MIT</dd>", `data-label="Quelle"`} {
		if !strings.Contains(body, w) {
			t.Errorf("German page lacks %q", w)
		}
	}

	// The switch keeps the pick in a cookie and goes back to the page; the
	// detour is no page view.
	views := s.w.stats.days(1)[0].Views
	rec := s.do("GET", "/?lang=de", nil, nil, map[string]string{"Accept": "text/html", "Accept-Language": "en"})
	var picked *http.Cookie
	for _, c := range rec.Result().Cookies() {
		if c.Name == langCookie {
			picked = c
		}
	}
	if rec.Code != http.StatusSeeOther || rec.Header().Get("Location") != "/" || picked == nil || picked.Value != "de" ||
		!picked.Secure || !picked.HttpOnly || picked.MaxAge <= 0 {
		t.Fatalf("switch: %d %q %+v", rec.Code, rec.Header().Get("Location"), picked)
	}
	if !strings.Contains(page("en", picked), `<html lang="de">`) {
		t.Fatal("the picked language does not stick")
	}
	if got := s.w.stats.days(1)[0].Views; got != views+1 {
		t.Fatalf("views %d, want %d", got, views+1)
	}
	if rec := s.do("GET", "/?lang=fr", nil, nil, map[string]string{"Accept": "text/html"}); rec.Code != http.StatusSeeOther ||
		len(rec.Result().Cookies()) != 0 {
		t.Fatalf("unknown language: %d %v", rec.Code, rec.Result().Cookies())
	}
	if rec := s.do("GET", "/?lang=de", nil, nil, nil); rec.Code != 200 ||
		!strings.HasPrefix(rec.Header().Get("Content-Type"), "application/json") {
		t.Fatalf("the feed must ignore ?lang: %d", rec.Code)
	}

	if _, err := s.h.remove(src.ID); err != nil {
		t.Fatal(err)
	}
	english(page("en", nil), "Withdrawn (1)", "withdrawn, source removed", "1.1.0 withdrawn", "No sources yet.",
		"No packages yet.", "0 packages")
}

func TestPageLang(t *testing.T) {
	for header, want := range map[string]lang{
		"":                                    en,
		"en-US,en;q=0.9":                      en,
		"de-DE,de;q=0.9,en;q=0.8":             de,
		"de_DE":                               de,
		"DE-at":                               de,
		"bg-BG,bg;q=0.9":                      en,
		"fr-FR, fr;q=0.9, de;q=0.8, en;q=0.5": de,
		"en-GB;q=0.5, de;q=0.4":               en,
		"de;q=0, en;q=0.1":                    en,
		"*":                                   en,
	} {
		r := httptest.NewRequest("GET", "/", nil)
		r.Header.Set("Accept-Language", header)
		if got := pageLang(r); got != want {
			t.Errorf("%q: %s, want %s", header, got, want)
		}
	}
	r := httptest.NewRequest("GET", "/", nil)
	r.Header.Set("Accept-Language", "de")
	r.AddCookie(&http.Cookie{Name: langCookie, Value: "en"})
	if pageLang(r) != en {
		t.Error("the switch's pick must come first")
	}
	r.Header.Del("Cookie")
	r.AddCookie(&http.Cookie{Name: langCookie, Value: "fr"})
	if pageLang(r) != de {
		t.Error("an unknown pick must leave it to the browser")
	}
	old := time.Date(2020, 1, 2, 3, 4, 0, 0, berlin).Unix()
	if got := when(en, old); got != "Jan 2, 2020, 03:04" {
		t.Errorf("when en: %q", got)
	}
	if got := when(de, old); got != "02.01.2020 03:04" {
		t.Errorf("when de: %q", got)
	}
}

// Every German text the page or the code looks up has its English.
func TestEnglishForEveryText(t *testing.T) {
	page, err := webFiles.ReadFile("web/public.html")
	if err != nil {
		t.Fatal(err)
	}
	code, err := os.ReadFile("web.go")
	if err != nil {
		t.Fatal(err)
	}
	var texts []string
	for _, m := range regexp.MustCompile(`\.T "([^"]*)"`).FindAllStringSubmatch(string(page), -1) {
		texts = append(texts, m[1])
	}
	for _, m := range regexp.MustCompile(`\.Plural [^"]*"([^"]*)" "([^"]*)"`).FindAllStringSubmatch(string(page), -1) {
		texts = append(texts, m[1], m[2])
	}
	for _, m := range regexp.MustCompile(`\bl\.T\("([^"]*)"\)`).FindAllStringSubmatch(string(code), -1) {
		texts = append(texts, m[1])
	}
	if len(texts) < 30 {
		t.Fatalf("only %d texts found: the patterns are off", len(texts))
	}
	for _, s := range texts {
		if _, ok := english[s]; !ok {
			t.Errorf("no English for %q", s)
		}
	}
}

func TestAboutOf(t *testing.T) {
	a := aboutOf([]byte(`{"id":"x","summary":"From the entry.","license":"MIT","manifest":{"summary":"From the manifest.",` +
		`"license":"GPL","capabilities":["service","","net.outbound:example.org:443"],` +
		`"authors":[{"name":"Ann","url":"https://example.org"},"Bob",{"url":"nameless"},7]}}`))
	if a.Summary != "From the entry." || a.License != "MIT" || a.Authors != "Ann, Bob" ||
		strings.Join(a.Caps, " ") != "service net.outbound:example.org:443" {
		t.Fatalf("%+v", a)
	}
	// The manifest fills in what the entry lacks; odd shapes stay empty and
	// leave the rest alone.
	a = aboutOf([]byte(`{"id":"x","license":{"spdx":"MIT"},"manifest":{"summary":"From the manifest.","license":"GPL",` +
		`"capabilities":"service","authors":"Ann"}}`))
	if a.Summary != "From the manifest." || a.License != "GPL" || a.Authors != "" || a.Caps != nil {
		t.Fatalf("%+v", a)
	}
	if a := aboutOf([]byte(`not json`)); a.Summary != "" || a.Caps != nil {
		t.Fatalf("%+v", a)
	}
}
