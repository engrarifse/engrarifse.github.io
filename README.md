# Portfolio page

My portfolio: https://engrarifse.github.io

Plain HTML and CSS. The text is in `index.html`, colors and layout are in `style.css`, pictures are in `img`.

## What the page does by itself

`update_page.py` runs every day and after each push:

- A new public repository comes into the project table, with its About text from GitHub.
- A new paper that is public on ORCID comes into the publications, with the data from Crossref.
- The number of projects is always right.

It writes only between the marks in `index.html`, for example `<!-- new-projects:start -->`. If a service does not answer, that part stays as it is.

Tests: `python -m unittest discover tests`

I built this page with the help of AI tools.

The font is Barlow, see [fonts/OFL.txt](fonts/OFL.txt). Road pictures come from [comma10k](https://github.com/commaai/comma10k), MIT license.
