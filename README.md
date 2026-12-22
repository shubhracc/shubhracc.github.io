# Shubhra Chowdhury · portfolio

Plain HTML, CSS and JavaScript. No build step.

- `projects.js` – **every project lives here.** Add one by copying a block (instructions at the top of the file). A project's `tint` sets the colour of its section.
- `content.js` – all the words on the home page (intro, About, Work, Tools, contact)
- `colors.js` – **every colour lives here**: the site's light and dark colours, and the named CAD colours (red, gray, blue…) that every 3D model is drawn in
- `index.html` – the page itself, including the orange opening with the line drawing robot
- `site.css` – layout and type (Mona Sans)
- `main.js` – builds the home and project pages from `content.js` and `projects.js`
- `styles.css` – only used by `admin.html` now
- `assets/models/` 3D models (.glb) · `assets/drawings/` drawing PDFs and sheet images · `assets/img/` card pictures

The robot in the opening is `assets/img/hero-robot.webp`. Its dashed marker line is drawn in `index.html`: the dashes were projected from the robot's CAD onto the floor, so they shrink with distance, and the robot drives in 40 mm on load. If you re-render that picture, the line has to be worked out again for the new camera.

Each project gets its own link: `yoursite/#/project-id`.

## Adding things
- **3D model:** export from Onshape as STEP, then convert to .glb (`tools/step2glb.py in.step out.glb`, needs `pip install cadquery-ocp trimesh`), put it in `assets/models/`, add `{ type: "model", src: ... }` to the project's `media`.
- **Drawing:** put the PDF in `assets/drawings/`, make page images with `pdftoppm -r 160 -png x.pdf assets/drawings/x`, add `{ type: "drawing", pages: [...], pdf: ... }`.
- **Photo:** `{ type: "image", src: "assets/img/x.jpg", caption: "..." }`.
- Give a project a `cover` image to show it as a big section on the home page; leave it out to list it under "Other things I've worked on".

## How the 3D models look
- `tools/step2glb.py` keeps sharp creases, adds black CAD edge lines, and gives bolts, heatsinks and nozzles a metal finish.
- The 3D viewer uses model-viewer's neutral lighting, which matches the ray-traced pictures. Settings are the `VIEWER` line near the top of `main.js`.

## Preview locally
`python3 -m http.server` in this folder, then open http://localhost:8000.

## Hosting (free)
GitHub Pages: push to a public repo, then Settings → Pages → Deploy from branch `main`, folder `/`.

## Ray-traced card pictures
`tools/render_still.py` renders a .glb with Blender's Cycles ray tracer, using the CAD colours in `colors.js`:
`python tools/render_still.py assets/models/x.glb out.png --orbit 215 70` (needs `pip install bpy`, Python 3.13). About 2–3 minutes per picture on a 4-core CPU. The upload pipeline crops it and fades the floor shadow into a soft pool (`soften()` in `tools/process_uploads.py`) so it sits on any section colour, then saves it as .webp in `assets/img/`.

## Admin page (private)
`admin.html` is not linked anywhere. Open `https://shubhracc.github.io/admin.html`, paste a fine-grained GitHub key for this repo (Contents and Actions: read and write) and it unlocks only for the `shubhracc` account.
The key is kept only in that tab, so you paste it again each time you open the page in a new one.
- **Upload CAD:** pick a STEP file and fill in the details. It's committed to `uploads/`, and the GitHub Action (`.github/workflows/cad.yml`) converts it, ray-traces a card picture, adds it to `projects-added.js`, and deletes the upload.
- **Colours:** colour pickers for everything in `colors.js`, previewed live. Saving commits `colors.js`; if CAD colours changed, the Action re-renders the card pictures.

## Visitor counts

`analytics.js` sends page views to GoatCounter (free, no cookies). Sign up at
https://www.goatcounter.com with the code set in that file, then see stats at
https://shubhracc.goatcounter.com. Each project page is counted separately.

## Caching

Script and style links carry `?v=<timestamp>` so browsers pick up new versions. Bump it after hand edits (the CAD pipeline bumps it itself).

## Editing text and adding files (admin page)

- **Edit text** tab: every word on the home and About pages (stored in `content.js`), plus each project's title, text, tags, card picture, captions and order (`projects.js`). Nothing is saved until you press Save.
- **New project / files** tab: start a project or add to one. Text, PDFs, pictures, videos and other files go up straight away; a STEP file goes through the GitHub Action (convert + ray-trace) with any other files riding along.
- Uploaded files land in `assets/files/<project>/` and are public. Web page types (.html, .svg and similar) are refused because they can run code on the site: zip them first.

## Security

- `index.html` and `admin.html` each start with a Content-Security-Policy tag: the list of places allowed to run scripts or receive data. If you add an outside service, add its address there or the browser will block it.
- The 3D viewer (model-viewer 4.0.0) is served from `assets/vendor/`, not a CDN. To update it, copy `dist/model-viewer.min.js` from the npm package and change the file name in both pages.
