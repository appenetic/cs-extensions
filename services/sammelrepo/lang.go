package main

import (
	"net/http"
	"strconv"
	"strings"
)

// lang is the language of the public page, German or English. The template
// and the code keep the German texts; English is looked up by them. The admin
// pages stay German: only the operator sees them.
type lang string

const (
	de lang = "de"
	en lang = "en"
)

// langCookie keeps the language picked on the page's switch.
const langCookie = "__Host-sprache"

func parseLang(s string) (lang, bool) {
	switch s {
	case "de":
		return de, true
	case "en":
		return en, true
	}
	return "", false
}

// pageLang is the visitor's pick on the switch, else whichever of German and
// English the browser ranks higher, else English: the community is
// international.
func pageLang(r *http.Request) lang {
	if c, err := r.Cookie(langCookie); err == nil {
		if l, ok := parseLang(c.Value); ok {
			return l
		}
	}
	best, bestQ := en, 0.0
	for _, part := range strings.Split(r.Header.Get("Accept-Language"), ",") {
		tag, params, _ := strings.Cut(part, ";")
		q := 1.0
		if v, ok := strings.CutPrefix(strings.TrimSpace(params), "q="); ok {
			if f, err := strconv.ParseFloat(v, 64); err == nil {
				q = f
			}
		}
		primary := strings.ToLower(strings.TrimSpace(tag))
		if i := strings.IndexAny(primary, "-_"); i >= 0 {
			primary = primary[:i]
		}
		if l, ok := parseLang(primary); ok && q > bestQ {
			best, bestQ = l, q
		}
	}
	return best
}

// english holds the public page's texts in English, by their German wording.
var english = map[string]string{
	// page
	"Ein CoilShift-Repository, das die Pakete mehrerer Repositories bündelt.":                                                                        "A CoilShift repository that bundles the packages of several repositories.",
	"Ein CoilShift-Repository, das die Pakete von %d Repositories bündelt. Einmal im Auto eintragen, und die Updates aller Quellen kommen von hier.": "A CoilShift repository that bundles the packages of %d repositories. Add it to your car once, and the updates of all sources come from here.",
	"Sprache":  "Language",
	"Kopieren": "Copy",
	"Kopiert":  "Copied",
	"In CoilShift unter Repositories hinzufügen": "Add it in CoilShift under Repositories",
	"zuletzt geändert":                           "last changed",
	"Zuletzt geändert":                           "Recent changes",
	"Noch keine Änderungen.":                     "No changes yet.",
	"Paket":                                      "Package",
	"Pakete":                                     "Packages",
	"Quelle":                                     "Source",
	"Quellen":                                    "Sources",
	"Geändert":                                   "Changed",
	"Noch keine Pakete.":                         "No packages yet.",
	"Zurückgezogen":                              "Withdrawn",
	"Keine Beschreibung.":                        "No description.",
	"Rechte":                                     "Permissions",
	"Von":                                        "By",
	"Lizenz":                                     "License",
	"Noch keine Quellen.":                        "No sources yet.",
	"Die Pakete stammen unverändert aus ihren Quellen; das Sammel-Repo prüft Prüfsummen und hält jede Version vor, die im Feed steht.": "The packages come unchanged from their sources; this repository checks their checksums and keeps every version that is in the feed.",
	// times
	"noch nie":    "never",
	"gerade eben": "just now",
	"vor %d Min.": "%d min ago",
	"vor %d Std.": "%d h ago",
	"am %s":       "on %s",
	// events and packages
	"neu im Feed":                    "new in the feed",
	"geändert":                       "changed",
	"zurückgezogen":                  "withdrawn",
	"zurückgezogen, Quelle entfernt": "withdrawn, source removed",
	"zurückgezogen, nicht mehr im Repository": "withdrawn, no longer in its repository",
	"vom Anbieter zurückgezogen":              "withdrawn by its publisher",
}

// T is a text in the language, by its German wording.
func (l lang) T(german string) string {
	if l == en {
		if s, ok := english[german]; ok {
			return s
		}
	}
	return german
}

// Plural counts things: "1 Paket", "3 packages". German nouns keep their
// capital letter inside a sentence, English ones do not.
func (l lang) Plural(n int, one, many string) string {
	word := many
	if n == 1 {
		word = one
	}
	word = l.T(word)
	if l == en {
		word = strings.ToLower(word)
	}
	return strconv.Itoa(n) + " " + word
}
