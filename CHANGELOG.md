# Changelog

All notable changes to Comanche Dogs. The version lives in `dogs_app/__init__.py`
(`__version__`) and is bumped by one patch level on every merge to `main`. Entries are shown on
the About page, so write bullets as plain text (no Markdown formatting).

## [2.0.4] - 2026-12-23
- Add weight history: log dated weights in lbs or kg with notes, and see the current weight, the change since last time, a chart and the full history on each dog's page

## [2.0.3] - 2026-11-25
- Add a favicon (orange paw print): favicon.ico at the site root plus SVG, 32 px PNG and Apple touch icon, linked from every page.

## [2.0.2] - 2026-09-24
- Add CHANGELOG.md, move the version to dogs_app.__version__, and make the About page version link to a changelog view
- CI: failing tests now block the image build and production deploy; coverage measured on dogs_app
- Add MIT License

## [2.0.1] - 2026-01-01
- Baseline: Flask app-factory refactor with dog profiles, photo galleries and slideshow, medical records, vaccination tracking, role-based users, and version/build info on the About page
