import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
import update_page as u      # noqa: E402

PAGE = re.sub(r"(<!-- (new-projects|new-papers):start -->).*?(<!-- \2:end -->)", r"\1\3", (ROOT / "index.html").read_text(encoding="utf-8"), flags=re.S)
KNOWN = sorted(set(re.findall(r"https://github\.com/engrarifse/([\w.-]+)", PAGE)))


def repo(name, **more):
    return {"name": name, "fork": False, "archived": False, "private": False, "size": 5, "created_at": "2026-12-20T10:00:00Z", "description": "Text", **more}


def work(doi, kind="journal-article"):
    return {"external-ids": {"external-id": [{"external-id-type": "doi", "external-id-value": doi}]}, "work-summary": [{"type": kind}]}


CROSSREF = {"message": {"DOI": "10.1/new", "title": ["Tests <i>for</i> A & B"], "issued": {"date-parts": [[2027, 3]]}, "container-title": ["Journal"], "volume": "3", "issue": "2", "page": "1-9",
                        "author": [{"given": "Md Arifur", "family": "Rahman"}, {"given": "Zia", "family": "Rahman"}]}}


class Page(unittest.TestCase):
    def run_page(self, repos, works=(), start=PAGE):
        def get(url):
            if "api.github.com" in url:
                answer = repos
            elif "orcid.org" in url:
                answer = works if works is None else {"group": list(works)}
            else:
                answer = CROSSREF if "new" in url else None
            if answer is None:
                raise u.NoAnswer(url)
            return answer
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "index.html"
            path.write_text(start, encoding="utf-8")
            u.main(path, get)
            return path.read_text(encoding="utf-8")

    def test_new_project_appears_once_and_the_number_is_right(self):
        repos = [repo(n, created_at="2026-11-01T00:00:00Z") for n in KNOWN] + [repo("lidar-test", description='Tests <script> & "more"')]
        page = self.run_page(repos)
        self.assertEqual(page.count("engrarifse/lidar-test"), 1)
        self.assertIn("Tests &amp; &quot;more&quot;", page)
        self.assertNotIn("<script", page)
        self.assertIn(f"<!-- count:start -->{len(KNOWN) + 1}<!-- count:end -->", page)
        self.assertEqual(self.run_page(repos, start=page), page)

    def test_other_repositories_stay_out(self):
        page = self.run_page([repo(n) for n in KNOWN] + [repo("engrarifse"), repo("engrarifse.github.io"), repo("a-fork", fork=True), repo("secret", private=True), repo("empty", size=0), repo("old", created_at="2020-01-01T00:00:00Z")])
        for name in ("a-fork", "secret", "empty", "engrarifse/old", "engrarifse/engrarifse"):
            self.assertNotIn(name, page)

    def test_deleted_project_leaves_the_table(self):
        page = self.run_page([repo(n) for n in KNOWN] + [repo("lidar-test")])
        self.assertNotIn("lidar-test", self.run_page([repo(n) for n in KNOWN], start=page))

    def test_new_paper_appears_and_known_papers_stay_single(self):
        page = self.run_page([repo(n) for n in KNOWN], [work("https://doi.org/10.1/NEW"), work("10.4018/IJIIT.2015100101"), work("10.5281/zenodo.1", "software")])
        self.assertIn('<strong>M. A. Rahman</strong>, Z. Rahman. <a href="https://doi.org/10.1/new">Tests for A &amp; B</a>. Journal 3(2), 1–9, 2027.', page)
        self.assertEqual(page.count("10.4018/IJIIT.2015100101"), 1)
        self.assertNotIn("zenodo", page)

    def test_no_answer_changes_nothing(self):
        full = self.run_page([repo(n) for n in KNOWN] + [repo("lidar-test")], [work("10.1/new")])
        self.assertEqual(self.run_page(None, None, start=full), full)
        self.assertEqual(self.run_page([], [work("10.1/unknown")], start=full), full)

    def test_text_written_by_hand_is_never_touched(self):
        cut = lambda t: re.sub(r"<!-- ([\w-]+):start -->.*?<!-- \1:end -->", "", t, flags=re.S)      # noqa: E731
        self.assertEqual(cut(self.run_page([repo("lidar-test")], [work("10.1/new")])), cut(PAGE))


if __name__ == "__main__":
    unittest.main()
