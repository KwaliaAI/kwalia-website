#!/usr/bin/env python3
"""Regression tests for catalogue selection, source mapping and migration proof."""
import copy
import hashlib
import json
import unittest

from build_books_json import ROOT, announcement_html, build_row, encode, generate, live_channels, presentation_for, legacy_public, single_amazon, fiction_stores


class BooksBuilderTests(unittest.TestCase):
    def test_bliss_imprint_uses_observed_channels_for_visibility(self):
        row = {"title_id": "bliss-example", "title": "Approved sound",
               "imprint": "kwalia-bliss", "series_title": "Kwalia Bliss",
               "language": "eng", "isbn_audio": "9781917717939",
               "blurb_300": "Approved retailer description.",
               "channel_delivery_status": {"bookwire": {"status": "live"}}}
        books, decisions = generate([row], self.overlay)
        self.assertEqual(books[0]["imprint"], "Kwalia Bliss")
        self.assertEqual(books[0]["formats"][0]["type"], "audiobook")
        self.assertTrue(decisions[0]["visible"])
        row["channel_delivery_status"]["bookwire"]["status"] = "accepted"
        books, decisions = generate([row], self.overlay)
        self.assertFalse(books[0]["siteVisible"])
        self.assertFalse(decisions[0]["visible"])

    def setUp(self):
        self.overlay = json.loads((ROOT / "data/books.overrides.json").read_bytes())
        self.row = {"title_id": "example", "title": "Approved title", "imprint": "kwalia-books",
                    "language": "eng", "isbn_eb": "9781917717724", "blurb_300": "Exact approved description.\nSecond paragraph.",
                    "price_eb_gbp": 4.99, "channel_delivery_status": {"bookwire": {"status": "live"}}}

    def test_major_shop_order_applies_after_audiobook_and_legacy_overrides(self):
        links = [{"name": name, "url": "https://example.com/" + str(i), "type": "book"}
                 for i, name in enumerate(["Heise", "Storytel", "Google Play Books", "Apple Books", "Amazon", "Kobo", "Barnes & Noble", "Amazon"])]
        self.row["title_id"] = "example"
        overlay = copy.deepcopy(self.overlay)
        overlay["deferred_updates"] = {"example": {"authority": "test", "fields": {"stores": links}}}
        links[4]["format"] = "ebook"
        links[7]["format"] = "hardcover"
        books, _ = generate([self.row], overlay)
        self.assertEqual([s["name"] for s in books[0]["stores"]],
                         ["Amazon", "Apple Books", "Google Play Books", "Kobo", "Barnes & Noble", "Storytel", "Heise"])
        self.assertEqual(books[0]["stores"][0]["url"], links[7]["url"])
        self.row["title_id"] = self.overlay["legacy_rows"][0]["id"]
        self.row["draft_metadata"] = {"kdp_asins": {"hardcover": self.overlay["legacy_rows"][0]["stores"][0]["url"].split('/dp/')[-1]}}
        self.row["distribution_plan"] = {"ebook": {"platform_links": links[:4]}}
        books, _ = generate([self.row], self.overlay)
        self.assertEqual(books[0]["stores"][0]["name"], "Amazon")
        self.assertEqual(books[0]["stores"][-1]["name"], "Heise")

    def test_mindkind_uses_one_apple_button_for_both_isbns(self):
        def edition(tid, language, isbn):
            shop = {"name": "Apple Books", "url": "https://example.com/" + language, "type": "book"}
            return {**self.row, "title_id": tid, "language": language, "isbn_eb": isbn,
                    "distribution_plan": {"ebook": {"platform_links": [shop]}}}

        rows = [edition("mindkind", "eng", "9781917717137"), edition("mindkind-es", "spa", "9781917717090")]
        books, _ = generate(rows, self.overlay)
        self.assertEqual([b["id"] for b in books], ["mindkind"])
        apple, = [s for s in books[0]["stores"] if s["name"] == "Apple Books"]
        self.assertEqual((apple["url"], apple["urlEs"]), ("https://example.com/eng", "https://example.com/spa"))
        ebook = next(f for f in books[0]["formats"] if f["type"] == "ebook")
        self.assertEqual(ebook["isbnEs"], "978-1-917717-09-0")
        self.assertNotIn("urlEs", generate(rows[:1], self.overlay)[0][0]["stores"][0])

    def test_removed_hardback_does_not_restore_stale_kindle(self):
        stale = {"name": "Amazon", "url": "https://www.amazon.com/dp/B0FHMDY8QS", "type": "book"}
        asin = "1917717199"
        gone = {"name": "Amazon", "url": f"https://www.amazon.com/dp/{asin}?tag=test", "format": "hardcover"}
        shop = {"name": "Storytel", "url": "https://example.com/book", "type": "book"}
        self.assertEqual(single_amazon([gone, stale, shop], self.row), [shop])

    def test_payload_hold_keeps_declaration_and_ingram(self):
        for asin in ("1917717164", "1917717016", "1917717008", "1917717318"):
            link = {"name": "Amazon", "url": "https://www.amazon.com/dp/" + asin, "type": "book"}
            self.assertEqual(single_amazon([link], self.row), [] if asin == "1917717164" else [link])

    def test_amazon_prefers_hardback_then_paperback_then_existing_digital(self):
        links = [{"name": "Amazon", "url": "https://www.amazon.com/dp/" + kind, "format": kind}
                 for kind in ["ebook", "paperback", "hardcover"]]
        self.assertEqual(single_amazon(links, self.row), [links[2]])
        self.assertEqual(single_amazon(links[:2], self.row), [links[1]])
        self.assertEqual(single_amazon(links[:1], self.row), [links[0]])
        self.row["isbn_hc"] = "9781917717915"
        self.assertEqual(single_amazon(links[:2], self.row), [links[1]])

    def test_verified_hardback_replaces_legacy_series_or_kindle_target(self):
        old = {"name": "Amazon", "url": "https://www.amazon.com/dp/series", "type": "book"}
        hardback = {"name": "Amazon", "url": "https://www.amazon.com/dp/verified", "type": "book"}
        self.row["distribution_plan"] = {"hardcover": {"platform_links": [hardback]}}
        self.assertEqual(single_amazon([old], self.row), [{**hardback, "format": "hardcover"}])
        self.assertEqual(single_amazon([], self.row), [{**hardback, "format": "hardcover"}])

    def test_fiction_uses_same_rule_without_changing_story_or_description(self):
        book = {"id": "example", "synopsis": {"en": "Exact approved description."},
                "stores": [{"name": "Amazon", "url": "https://www.amazon.com/dp/kindle", "type": "book"},
                           {"name": "Kobo", "url": "https://example.com/ebook", "type": "book"}]}
        result = fiction_stores([book], [self.row])[0]
        self.assertEqual(result, book)

    def test_audio_fallback_and_missing_amazon_do_not_invent_urls(self):
        audio = {"name": "Amazon", "url": "https://www.amazon.com/dp/existing-audio", "type": "audiobook"}
        self.assertEqual(single_amazon([audio, audio], self.row), [audio])
        self.row["isbn_hc"] = "9781917717915"
        self.assertEqual(single_amazon([], self.row), [])

    def test_fiction_paperback_override_survives_repeat_generation(self):
        book = {"id": "example", "synopsis": {"en": "Approved copy"},
                "stores": [{"name": "Amazon", "url": "https://www.amazon.com/dp/old-kindle", "type": "book"}]}
        paperback = {"name": "Amazon", "url": "https://www.amazon.com/dp/verified-paperback", "type": "book", "format": "paperback"}
        overlay = {"legacy_rows": [], "presentation": {"example": {"stores": [paperback]}}}
        result = fiction_stores([book], [self.row], overlay)
        self.assertEqual(result, [{**book, "stores": [paperback]}])
        self.assertEqual(fiction_stores(result, [self.row], overlay), result)

    def test_baseline_exact_original_hash_and_eight_rows(self):
        self.assertEqual(len(self.overlay["legacy_rows"]), 8)
        self.assertEqual(hashlib.sha256(encode([legacy_public(row) for row in self.overlay["legacy_rows"]])).hexdigest(), self.overlay["baseline_sha256"])

    def test_import_is_not_channel_activation(self):
        for status in ("imported", "uploaded", "assets_uploaded", "submitted_for_review"):
            self.row["channel_delivery_status"]["bookwire"]["status"] = status
            self.row.update(lifecycle_stage="published", enable_for_sale=True)
            self.assertEqual(live_channels(self.row), [])

    def test_multiple_amazon_formats_have_explicit_format_labels(self):
        self.row["draft_metadata"] = {"kdp_asins": {"ebook": "B0HQHG2F8N", "paperback": "1917717776", "hardcover": "1917717768"},
                                      "kdp_format_status": {"ebook": "live", "paperback": "live", "hardcover": "live"}}
        stores = build_row(self.row, self.overlay, ["amazon-kdp"])["stores"]
        self.assertEqual([s["format"] for s in stores], ["ebook", "paperback", "hardcover"])
        self.assertEqual(len({s["url"] for s in stores}), 3)

    def test_verified_wide_link_survives_kdp_links(self):
        self.row["draft_metadata"] = {"kdp_asins": {"ebook": "B0HQHG2F8N"}, "kdp_format_status": {"ebook": "live"}}
        self.row["distribution_plan"] = {"ebook": {"platform_links": [{"name": "Storytel", "url": "https://example.com/verified", "type": "book"}]}}
        stores = build_row(self.row, self.overlay, ["amazon-kdp", "bookwire"])["stores"]
        self.assertEqual([s["name"] for s in stores], ["Amazon", "Storytel"])
        self.assertEqual(stores[-1]["format"], "ebook")

    def test_legacy_retailer_backfill_preserves_prose_and_existing_stores(self):
        old = self.overlay["legacy_rows"][0]
        self.row["title_id"] = old["id"]
        self.row["distribution_plan"] = {"ebook": {"platform_links": [{"name": "Storytel", "url": "https://example.com/verified", "type": "book"}]}}
        book = build_row(self.row, self.overlay, ["bookwire"])
        self.assertEqual({k:v for k,v in book.items() if k != "stores"}, {k:v for k,v in legacy_public(old).items() if k != "stores"})
        self.assertEqual(book["stores"][:-1], old["stores"])
        self.assertEqual(book["stores"][-1]["name"], "Storytel")

    def test_observed_legacy_edition_adds_missing_format_isbn(self):
        self.row["title_id"] = "your-constitution-claude"
        self.row["isbn_audio"] = "9781917717236"
        self.row["distribution_plan"] = {"audiobook": {"platform_links": [{"name": "Storytel", "url": "https://example.com/audio", "type": "audiobook"}]}}
        book = build_row(self.row, self.overlay, ["bookwire"])
        self.assertIn({"type": "audiobook", "isbn": "978-1-917717-23-6"}, book["formats"])

    def test_partial_kindle_with_stale_sale_flag(self):
        self.row.update(enable_for_sale=False, lifecycle_stage="production",
                        channel_delivery_status={"amazon-kdp": {"status": "partially_live"}},
                        draft_metadata={"kdp_format_status": {"ebook": "live", "paperback": "publishing"},
                                        "kdp_asins": {"ebook": "B0EXAMPLE1", "paperback": "B0EXAMPLE2"}})
        channels = live_channels(self.row)
        self.assertEqual(channels, ["amazon-kdp"])
        book = build_row(self.row, self.overlay, channels)
        self.assertEqual([s["url"] for s in book["stores"]], ["https://www.amazon.com/dp/B0EXAMPLE1"])

    def test_fiamma_and_translation_rows_excluded(self):
        fiamma = {**self.row, "title_id": "fiamma", "imprint": "fiamma-books"}
        spanish = {**self.row, "title_id": "example-es", "language": "spa"}
        books, _ = generate([self.row, fiamma, spanish], self.overlay)
        self.assertEqual([b["id"] for b in books], ["example"])

    def test_copy_prices_isbn_and_spanish_fallback(self):
        book = build_row(self.row, self.overlay, ["bookwire"])
        self.assertEqual(book["synopsis"], {"en": self.row["blurb_300"]})
        self.assertEqual(book["prices"], [{"type": "ebook", "amount": "£4.99"}])
        self.assertEqual(book["formats"], [{"type": "ebook", "isbn": "978-1-917717-72-4"}])
        self.assertEqual(book["coverImage"], {"en": "assets/9781917717724.jpg"})

    def test_bliss_kept_hidden_with_empty_stores(self):
        self.row.update(series_title="Kwalia Bliss", channel_delivery_status={},
                        isbn_audio=self.row.pop("isbn_eb"))
        books, _ = generate([self.row], self.overlay)
        self.assertIs(books[0]["siteVisible"], False)
        self.assertEqual(books[0]["stores"], [])
        self.assertEqual(books[0]["formats"][0]["type"], "audiobook")

    def test_live_bliss_uses_verified_links_without_legacy_visibility(self):
        self.row.update(title_id="bliss-example", series_title="Kwalia Bliss",
                        isbn_audio=self.row.pop("isbn_eb"), price_audio_gbp=7.99,
                        distribution_plan={"audiobook": {"platform_links": [{"name": "Spotify", "url": "https://example.com/verified-audio", "type": "audiobook"}]}})
        books, decisions = generate([self.row], self.overlay)
        self.assertTrue(decisions[0]["visible"])
        self.assertFalse(decisions[0]["legacyVisible"])
        self.assertNotIn("siteVisible", books[0])
        self.assertEqual(books[0]["stores"], self.row["distribution_plan"]["audiobook"]["platform_links"])
        self.assertEqual(books[0]["synopsis"]["en"], self.row["blurb_300"])
        self.assertEqual(books[0]["prices"], [{"type": "audiobook", "amount": "£7.99"}])

    def test_legacy_reader_preserves_every_approved_field_without_channels(self):
        old = next(r for r in self.overlay["legacy_rows"] if r["id"] == "your-constitution-claude")
        self.row["title_id"] = old["id"]
        book = build_row(self.row, self.overlay, [])
        self.assertEqual(book["stories"], old["stories"])
        self.assertEqual(book, legacy_public(old))

    def test_eight_legacy_rows_win_over_conflicting_catalogue_fields(self):
        rows = [{**self.row, "title_id": old["id"], "title": "Unapproved title",
                 "blurb_300": "Unapproved copy", "price_eb_gbp": 999,
                 "channel_delivery_status": {}} for old in reversed(self.overlay["legacy_rows"])]
        books, decisions = generate(rows, self.overlay)
        # Approved legacy prose/prices remain authoritative; retailer links are
        # separately governed by the verified-hardback rule.
        expected = []
        for old in self.overlay["legacy_rows"]:
            book = legacy_public(old)
            cover = self.overlay.get("presentation", {}).get(old["id"], {}).get("coverImage")
            if cover:
                book["coverImage"] = cover
            expected.append({k: v for k, v in book.items() if k != "stores"})
        self.assertEqual([{k: v for k, v in book.items() if k != "stores"} for book in books], expected)
        self.assertTrue(all(sum(s["name"] == "Amazon" for s in book["stores"]) <= 1 for book in books))
        self.assertTrue(all(d["visible"] and d["legacyVisible"] for d in decisions))
        self.assertEqual(next(b for b in books if b["id"] == "apophenia")["status"], "forthcoming")
        for row in rows:
            row["channel_delivery_status"] = {"bookwire": {"status": "live"}}
        self.assertEqual(generate(rows, self.overlay)[0], books)

    def test_legacy_exception_retires_when_marker_removed(self):
        overlay = copy.deepcopy(self.overlay)
        old = overlay["legacy_rows"][0]
        old.pop("legacyVisible")
        row = {**self.row, "title_id": old["id"], "channel_delivery_status": {}}
        books, decisions = generate([row], overlay)
        self.assertIs(books[0]["siteVisible"], False)
        self.assertFalse(decisions[0]["visible"])

    def test_bliss_site_copy_preserves_retail_fields_and_source(self):
        self.row.update(title_id="bliss-001-shut-up-brain", series_title="Kwalia Bliss",
                        subtitle="4 Hours of Deep Brown Noise for Sleep")
        original = copy.deepcopy(self.row)
        without = copy.deepcopy(self.overlay)
        without.pop("bliss_site_copy")
        retail = build_row(self.row, without, ["bookwire"])
        site = build_row(self.row, self.overlay, ["bookwire"])
        self.assertEqual(self.row, original)
        self.assertEqual({k:v for k,v in site.items() if k not in ("title", "tag", "synopsis")},
                         {k:v for k,v in retail.items() if k not in ("title", "synopsis")})
        self.assertIn("4 Hours", retail["title"]["en"])
        self.assertNotIn("4 Hours", site["title"]["en"])
        self.row["title_id"] = "example"
        self.assertNotIn("tag", build_row(self.row, self.overlay, ["bookwire"]))

    def test_english_copy_override_refused(self):
        overlay = copy.deepcopy(self.overlay)
        overlay["presentation"]["example"] = {"synopsis": {"en": "Unauthorized"}}
        with self.assertRaisesRegex(ValueError, "cannot be overridden"):
            presentation_for("example", overlay)

    def test_commissioned_pending_listing_does_not_activate_stores(self):
        self.row.update(channel_delivery_status={"bookwire": {"status": "imported"}},
                        lifecycle_stage="production", enable_for_sale=False,
                        draft_metadata={"site_listing": {"visible": True, "authority": "Founder brief"}})
        books, decisions = generate([self.row], self.overlay)
        self.assertTrue(decisions[0]["visible"])
        self.assertEqual(decisions[0]["channels"], [])
        self.assertNotIn("siteVisible", books[0])
        self.assertEqual(books[0]["status"], "forthcoming")
        self.assertEqual(books[0]["stores"], [])

    def test_blocked_print_is_retained_in_catalogue_but_not_offered(self):
        self.row.update(isbn_pb="9781917717830", isbn_hc="9781917717823",
                        price_pb_gbp=11.99, price_hc_gbp=24.99,
                        channel_delivery_status={"amazon-kdp": {"status": "blocked"}},
                        draft_metadata={"site_listing": {"visible": True, "formats": ["ebook"]},
                                        "kdp_format_status": {"paperback": "blocked", "hardcover": "blocked"}})
        book = build_row(self.row, self.overlay, [])
        self.assertEqual([f["type"] for f in book["formats"]], ["ebook"])
        self.assertEqual([p["type"] for p in book["prices"]], ["ebook"])
        self.assertEqual(book["stores"], [])

    def test_committed_artifact_hashes(self):
        source = json.loads((ROOT / "data/books.source.json").read_bytes())
        for key, filename in (("books_sha256", "books.json"), ("overlay_sha256", "books.overrides.json")):
            self.assertEqual(source[key], hashlib.sha256((ROOT / "data" / filename).read_bytes()).hexdigest())
        self.assertEqual(len(source["catalogue_commit"]), 40)

    def test_next_release_leads_and_replaces_both_announcements_without_id_edit(self):
        older = {**self.row, "date_published": "2026-11-13", "series_title": "New Citizenships"}
        newer = {**self.row, "title_id": "next-release", "title": "Next registered title",
                 "date_published": "2026-11-19", "series_title": "New Citizenships",
                 "draft_metadata": {"cover_collection_number": 9}}
        future = {**self.row, "title_id": "not-live", "date_published": "2027-01-01",
                  "channel_delivery_status": {}, "draft_metadata": {"site_listing": {"visible": True}}}
        overlay = {k: v for k, v in self.overlay.items() if k != "announcement_id"}
        books, _ = generate([older, future, newer], overlay)
        self.assertEqual(books[0]["id"], "next-release")
        self.assertEqual(books[0]["announcement"], {
            "en": "Next registered title · Volume 9 of New Citizenships",
            "es": "Next registered title · Volumen 9 de New Citizenships"})
        self.assertNotIn("announcement", next(b for b in books if b["id"] == "not-live"))
        html = announcement_html('<a id="latest-release" href="#old" class="rail">Old</a>', books)
        self.assertIn('href="#next-release"', html)
        self.assertIn(books[0]["announcement"]["en"], html)

    def test_pinned_announcement_survives_a_newer_live_title(self):
        older = {**self.row, "date_published": "2026-11-13", "series_title": "New Citizenships"}
        newer = {**self.row, "title_id": "next-release", "title": "Next registered title",
                 "date_published": "2026-12-03", "series_title": "New Citizenships"}
        books, _ = generate([older, newer], {**self.overlay, "announcement_id": older["title_id"]})
        self.assertEqual(books[0]["id"], "next-release")
        self.assertNotIn("announcement", books[0])
        pinned = next(b for b in books if b.get("announcement"))
        self.assertEqual(pinned["id"], older["title_id"])
        key = self.overlay.get("announcement_key")
        if key:
            expected = {lang: json.loads((ROOT / "data/i18n" / (lang + ".json")).read_bytes())[key]
                        for lang in ("en", "es")}
            self.assertEqual(pinned["announcement"], expected)
        html = announcement_html('<a id="latest-release" href="#old">Old</a>', books)
        self.assertIn('#' + older["title_id"], html)

    def test_new_purchased_isbn_block(self):
        from build_books_json import dashed
        self.assertEqual(dashed("9781996014172"), "978-1-996014-17-2")
        with self.assertRaises(ValueError):
            dashed("9781234567890")

    def test_live_print_outgrows_pending_ebook_only_limit_without_unverified_links(self):
        self.row.update(isbn_pb="9781917717908", isbn_hc="9781917717915",
                        draft_metadata={"site_listing": {"visible": True, "formats": ["ebook"],
                                                        "verified_storefronts_only": True},
                                        "kdp_asins": {"ebook": "B0HRVN9Q6R"},
                                        "kdp_format_status": {"ebook": "live", "paperback": "live", "hardcover": "live"}},
                        distribution_plan={"ebook": {"platform_links": [{"name": "Heise", "url": "https://example.com/verified", "type": "book"}]}})
        book = build_row(self.row, self.overlay, ["amazon-kdp"])
        self.assertEqual(book["status"], "published")
        self.assertEqual({f["type"] for f in book["formats"]}, {"ebook", "paperback", "hardcover"})
        self.assertEqual([s["name"] for s in book["stores"]], ["Heise"])

    def test_committed_latest_and_static_fallback_agree(self):
        books = json.loads((ROOT / "data/books.json").read_bytes())
        html = (ROOT / "index.html").read_text()
        self.assertEqual(announcement_html(html, books), html)
        self.assertNotIn("catalogueOrder", html)
        latest = next(b for b in books if b.get("announcement"))
        self.assertEqual(latest["status"], "published")
        overlay = json.loads((ROOT / "data/books.overrides.json").read_bytes())
        if overlay.get("announcement_id"):
            self.assertEqual(latest["id"], overlay["announcement_id"])
        else:
            self.assertFalse(any(b.get("datePublished", "") > latest["datePublished"]
                                 for b in books if b["status"] == "published"
                                 and b.get("siteVisible") is not False
                                 and b["imprint"] not in ("Fiction", "Kwalia Bliss")))


if __name__ == "__main__":
    unittest.main()
