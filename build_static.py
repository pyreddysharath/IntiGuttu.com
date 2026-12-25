#!/usr/bin/env python3
"""Generate crawlable static pages for IntiGuttu.com.

The app (index.html + app.js) loads all of its content from JSON with
JavaScript, so a crawler that does not run JS sees only "Loading...".
This script renders the same JSON into plain HTML pages, plus real
About / Contact / Privacy / Disclaimer pages, sitemap.xml and robots.txt.

Run from the repo root:   python3 build_static.py
Re-run it whenever a section JSON file changes, then commit the output.
"""
import glob
import html
import json
import os
import re
import shutil

SITE = "https://intiguttu.com"
TODAY = "2026-12-25"
ROOT = os.path.dirname(os.path.abspath(__file__))

# Recipes whose steps are the generic placeholder text are left out of the
# static pages: they add no information and make the pages look thin.
GENERIC = re.compile(
    r"main ingredient|Prepare and cut the main|vegetables, protein or legumes|"
    r"flour or starch, sweetener|traditional simmering"
)
MIN_RECIPES_PER_PAGE = 3

SECTIONS = [
    ("tips", "Tips & Remedies", "remedies", "tips"),
    ("diy", "DIY Fixes", "diy", "diy"),
    ("recipes", "Recipes", "recipes", "recipes"),
    ("traditions", "Traditions", "traditions", "traditions"),
]

TAGLINES = {
    "tips": "Quick kitchen fixes, storage know-how, first-aid basics and home remedies.",
    "diy": "Safe, step-by-step fixes for small repairs and maintenance around the house.",
    "recipes": "Home-style recipes from every Indian state and from countries around the world.",
    "traditions": "Everyday customs of the Indian home and the practical reasons behind them.",
}

e = html.escape


def load(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as f:
        return json.load(f)


def nav(active=""):
    links = [("/tips/", "Tips & Remedies", "tips"), ("/diy/", "DIY Fixes", "diy"),
             ("/recipes/", "Recipes", "recipes"), ("/traditions/", "Traditions", "traditions"),
             ("/about/", "About", "about")]
    out = ['<nav class="sp-nav" aria-label="Main">']
    for href, label, key in links:
        cur = ' aria-current="page"' if key == active else ""
        out.append('<a href="%s"%s>%s</a>' % (href, cur, e(label)))
    out.append("</nav>")
    return "".join(out)


def footer():
    return (
        '<footer class="sp-footer"><div class="sp-wrap">'
        '<p><a href="/">Open the searchable app</a> &middot; <a href="/about/">About</a> &middot; '
        '<a href="/contact/">Contact</a> &middot; <a href="/privacy/">Privacy Policy</a> &middot; '
        '<a href="/disclaimer/">Disclaimer</a></p>'
        "<p>&copy; 2026 IntiGuttu.com. General household information, not professional advice.</p>"
        "</div></footer>"
    )


def page(path, title, desc, body, active="", jsonld=None, extra_head=""):
    canonical = SITE + path
    ld = ""
    if jsonld:
        ld = '<script type="application/ld+json">%s</script>' % json.dumps(jsonld, ensure_ascii=False)
    doc = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>%(title)s</title>
<meta name="description" content="%(desc)s">
<link rel="canonical" href="%(canon)s">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Inti Guttu">
<meta property="og:title" content="%(title)s">
<meta property="og:description" content="%(desc)s">
<meta property="og:url" content="%(canon)s">
<link rel="icon" href="/favicon/favicon.ico">
<link rel="icon" type="image/svg+xml" href="/favicon/favicon.svg">
<link rel="stylesheet" href="/css/static.css">
%(extra)s%(ld)s
</head>
<body>
<header class="sp-header"><div class="sp-wrap">
<a class="sp-brand" href="/">Inti Guttu <span>ఇంటి గుట్టు &middot; Home Secrets</span></a>
%(nav)s
</div></header>
<main class="sp-wrap sp-main">
%(body)s
</main>
%(footer)s
</body>
</html>
""" % dict(title=e(title), desc=e(desc), canon=canonical, nav=nav(active), body=body,
           footer=footer(), ld=ld, extra=extra_head)
    out = os.path.join(ROOT, path.strip("/"), "index.html")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(doc)
    return path


def render_item(item, ordered):
    h = ['<article class="sp-item"><h3>%s</h3>' % e(item["heading"])]
    meta = []
    if item.get("type"):
        meta.append(item["type"])
    if "veg" in item:
        meta.append("Vegetarian" if item["veg"] else "Non-vegetarian")
    if meta:
        h.append('<p class="sp-meta">%s</p>' % e(" · ".join(meta)))
    if item.get("precautionsFirst"):
        h.append('<div class="sp-caution"><strong>Precautions first</strong><ul>%s</ul></div>' %
                 "".join("<li>%s</li>" % e(x) for x in item["precautionsFirst"]))
    tag = "ol" if ordered else "ul"
    h.append("<%s>%s</%s>" % (tag, "".join("<li>%s</li>" % e(x) for x in item["details"]), tag))
    h.append("</article>")
    return "".join(h)


def word_count(items):
    return sum(len(" ".join(i["details"] + i.get("precautionsFirst", []) + [i["heading"]]).split())
               for i in items)


def build_simple_section(key, label, folder):
    man = load("sections/%s/manifest.json" % folder)
    toc, body, total = [], [], 0
    for cat in man["categories"]:
        d = load("sections/%s/%s" % (folder, cat["file"]))
        items = d["items"]
        total += len(items)
        toc.append('<li><a href="#%s">%s</a> <span>(%d)</span></li>' % (cat["slug"], e(cat["label"]), len(items)))
        body.append('<section class="sp-cat" id="%s"><h2>%s</h2>' % (cat["slug"], e(cat["label"])))
        body.extend(render_item(i, key == "diy") for i in items)
        body.append("</section>")
    intro = {
        "tips": "Each tip below states the problem and the fix in the order you should do it. Home remedies and first-aid notes describe common household practice. They do not replace a doctor: see a medical professional for anything serious.",
        "diy": "Every fix starts with the precautions to take first, then the steps in order. These jobs are limited to what a careful non-professional can do. Mains electrical work, gas and structural repairs belong with a qualified technician.",
        "traditions": "Each entry describes a household custom and the practical reason usually given for it. Practices vary by region and family. They are recorded here as common practice, not as scientific proof or religious authority.",
    }[key]
    html_body = (
        '<h1>%s</h1><p class="sp-lead">%s</p><p>%s</p>'
        '<p><a class="sp-btn" href="/">Search these in the app</a></p>'
        '<h2 class="sp-toc-h">In this section (%d entries)</h2><ul class="sp-toc">%s</ul>%s'
    ) % (e(label), e(TAGLINES[key]), e(intro), total, "".join(toc), "".join(body))
    ld = {"@context": "https://schema.org", "@type": "CollectionPage", "name": label + " - Inti Guttu",
          "url": SITE + "/%s/" % key, "inLanguage": "en", "isPartOf": {"@type": "WebSite", "name": "Inti Guttu", "url": SITE}}
    page("/%s/" % key, "%s - Inti Guttu" % label, TAGLINES[key], html_body, active=key, jsonld=ld)
    return total


def build_recipes():
    man = load("sections/recipes/manifest.json")
    regions = {"india": [], "global": []}
    sitemap, kept_total, skipped = [], 0, 0
    for cat in man["categories"]:
        d = load("sections/recipes/" + cat["file"])
        good = [i for i in d["items"] if not GENERIC.search(" ".join(i["details"]))]
        skipped += len(d["items"]) - len(good)
        if len(good) < MIN_RECIPES_PER_PAGE:
            continue
        kept_total += len(good)
        path = "/recipes/%s/" % cat["slug"]
        where = "India" if cat["region"] == "india" else "world"
        body = (
            '<p class="sp-crumb"><a href="/recipes/">Recipes</a> &rsaquo; %s</p><h1>%s recipes</h1>'
            '<p class="sp-lead">%d home-style %s dishes with ingredients and method.</p>'
            '<p><a class="sp-btn" href="/">Search all recipes in the app</a></p>%s'
        ) % (e(cat["label"]), e(cat["label"]), len(good),
             "Indian" if cat["region"] == "india" else "traditional",
             "".join(render_item(i, True) for i in good))
        page(path, "%s recipes - Inti Guttu" % cat["label"],
             "%d traditional %s recipes from %s with ingredients and steps." % (len(good), cat["label"], cat["label"]),
             body, active="recipes",
             jsonld={"@context": "https://schema.org", "@type": "CollectionPage",
                     "name": "%s recipes" % cat["label"], "url": SITE + path})
        regions[cat["region"]].append((cat["label"], path, len(good)))
        sitemap.append(path)
    idx = ['<h1>Recipes</h1><p class="sp-lead">%s</p>' % e(TAGLINES["recipes"]),
           "<p>Pick a state or country to see its dishes. Each page lists ingredients and the method, step by step. "
           'You can also <a href="/">search and filter every recipe by veg / non-veg and dish type in the app</a>.</p>']
    for title, key in (("Indian states and regions", "india"), ("Countries around the world", "global")):
        idx.append("<h2>%s</h2><ul class=\"sp-toc\">%s</ul>" % (
            title, "".join('<li><a href="%s">%s</a> <span>(%d)</span></li>' % (p, e(l), n)
                           for l, p, n in sorted(regions[key]))))
    page("/recipes/", "Recipes - Inti Guttu", TAGLINES["recipes"], "".join(idx), active="recipes")
    return kept_total, skipped, sitemap


STATIC_TEXT = {}


def info_pages():
    privacy = load("config/privacy-policy.json")
    disclaimer = load("config/disclaimer.json")

    about = """
<h1>About Inti Guttu</h1>
<p class="sp-lead">Inti Guttu (ఇంటి గుట్టు) means "home secrets": the small bits of know-how that keep a household running.</p>
<h2>What this site is</h2>
<p>Inti Guttu is a free reference for everyday life at home, written with Indian households in mind. It gathers practical answers in four sections: <a href="/tips/">Tips &amp; Remedies</a>, <a href="/diy/">DIY Fixes</a>, <a href="/recipes/">Recipes</a> and <a href="/traditions/">Traditions</a>. Every entry is short enough to read in a minute and is organised so you can find it by browsing a category or by searching in the app.</p>
<h2>What you will find</h2>
<ul>
<li><strong>Tips &amp; Remedies:</strong> how to rescue a dish that went wrong, store food and kitchen supplies, and handle minor first-aid and home-remedy situations.</li>
<li><strong>DIY Fixes:</strong> electrical, plumbing, appliance, cleaning, furniture, gadget and vehicle basics. Each fix begins with precautions, then lists the steps in order.</li>
<li><strong>Recipes:</strong> home-style dishes from Indian states and regions and from countries around the world, with veg / non-veg and dish-type filters in the app.</li>
<li><strong>Traditions:</strong> customs such as how a home entrance is treated, how food is preserved and what spices are used for, together with the practical reason usually given.</li>
</ul>
<h2>How the content is prepared</h2>
<p>Entries are compiled and edited by the site owner from common household practice and widely published references, then written in plain language. Where a task can be dangerous, the entry says so and the precautions come first. Traditions are recorded as customs; they are not offered as scientific proof or as religious instruction.</p>
<h2>Safety and limits</h2>
<p>This site is general information, not professional advice. It does not replace a doctor, a licensed electrician, a plumber or another qualified technician. See the <a href="/disclaimer/">disclaimer</a> for details.</p>
<h2>Corrections and contributions</h2>
<p>If something here is wrong, unclear or missing, please tell us. The <a href="/contact/">contact page</a> explains how to send a correction, a tip or a recipe.</p>
"""
    page("/about/", "About Inti Guttu - Home Tips, Remedies, DIY Fixes, Recipes and Traditions",
         "About Inti Guttu: a free household reference with tips, home remedies, DIY fixes, recipes and traditions for Indian homes.",
         about, active="about",
         jsonld={"@context": "https://schema.org", "@type": "AboutPage", "name": "About Inti Guttu", "url": SITE + "/about/"})

    contact = """
<h1>Contact Inti Guttu</h1>
<p class="sp-lead">Found a mistake, or have a tip, remedy, fix or recipe to share? We read every message.</p>
<h2>Send a message</h2>
<p>Open the <a href="/">app</a> and scroll to the bottom of any page. There you will find:</p>
<ul>
<li><strong>Contribute:</strong> share a tip, remedy, DIY fix or recipe that is missing. Choose the section, add your name and describe it.</li>
<li><strong>Feedback</strong> (speech-bubble icon): report a correction, a problem with the site or any suggestion.</li>
</ul>
<p>Submissions are reviewed by hand. Contributions we publish may be edited for clarity and safety.</p>
<h2>What to include in a correction</h2>
<p>Name the page and entry, say what is wrong and, if you can, what the correct information is. That makes it quick to check and fix.</p>
"""
    page("/contact/", "Contact - Inti Guttu", "How to send a correction, tip, remedy, DIY fix or recipe to Inti Guttu.",
         contact)

    def doc(title, d, extra=""):
        return "<h1>%s</h1>%s%s" % (e(title), "".join("<p>%s</p>" % e(p) for p in d["paragraphs"]), extra)

    priv_extra = """
<h2>Advertising choices</h2>
<p>To opt out of personalised advertising, visit <a href="https://www.google.com/settings/ads" rel="noopener">Google Ads Settings</a>. To learn how Google uses information from sites that use its services, see <a href="https://policies.google.com/technologies/partner-sites" rel="noopener">policies.google.com/technologies/partner-sites</a>.</p>
"""
    page("/privacy/", "Privacy Policy - Inti Guttu", "How Inti Guttu handles your information, cookies and advertising.",
         doc("Privacy Policy", privacy, priv_extra))
    page("/disclaimer/", "Disclaimer - Inti Guttu", "Inti Guttu provides general household information, not professional advice.",
         doc("Disclaimer", disclaimer,
             "<p>Home remedies, first-aid notes and traditions are shared as general information and common practice. "
             "Repairs involving mains electricity, gas or structure should be done by a qualified professional. "
             "Use the information on this site at your own risk.</p>"))
    return ["/about/", "/contact/", "/privacy/", "/disclaimer/"]


def write_sitemap_and_robots(paths):
    urls = ["/"] + paths
    xml = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for p in urls:
        xml.append("<url><loc>%s%s</loc><lastmod>%s</lastmod></url>" % (SITE, p, TODAY))
    xml.append("</urlset>")
    with open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8") as f:
        f.write("\n".join(xml) + "\n")
    with open(os.path.join(ROOT, "robots.txt"), "w", encoding="utf-8") as f:
        f.write("User-agent: *\nAllow: /\n\nSitemap: %s/sitemap.xml\n" % SITE)


def main():
    # clear previously generated folders
    for d in ("tips", "diy", "recipes", "traditions", "about", "contact", "privacy", "disclaimer"):
        shutil.rmtree(os.path.join(ROOT, d), ignore_errors=True)
    paths, counts = [], {}
    for key, label, folder, _ in SECTIONS:
        if key == "recipes":
            continue
        counts[key] = build_simple_section(key, label, folder)
        paths.append("/%s/" % key)
    kept, skipped, rpaths = build_recipes()
    counts["recipes"] = kept
    paths.append("/recipes/")
    paths.extend(rpaths)
    paths.extend(info_pages())
    write_sitemap_and_robots(paths)
    print("pages:", len(paths) + 1, "| entries:", counts, "| generic recipes left out:", skipped)


if __name__ == "__main__":
    main()
