# Decisions

- **Web first, mobile later.** Analysis runs on the server behind an HTTP API, so a mobile app can reuse it.
- **Tools live in the project folder.** Python, Node, ffmpeg and their caches sit in `.tools/` on D:, because C: is nearly full. Nothing is added to the system PATH.
- **Footage, datasets and weights stay out of git.** The videos show other people, and the files are large.
- **Accuracy before features.** Each analysis stage is measured on held-out footage before the next one relies on it.
- **The analysis result has one fixed shape.** `Analysis` in `backend/app/schemas.py` is what the engine must produce. The pages are built on it, so the engine can be added without changing them.
- **SQLite on this computer, PostgreSQL when hosted.** The code avoids anything only one of them has.
- **Videos are received as one raw stream, straight into `data/app`.** The usual form upload would first fill the temp folder on C:.
- **Measurements the camera can't judge are marked "not sure".** They are listed apart, and never count towards history or a better or worse verdict.
- **Good ranges are calculated, not written by hand.** `python -m app.form.ranges` works them out from measured professional shots. Adding more tracked shots and running it again updates them. The limits where a fix is suggested are still estimates.
- **A fix is only sure when the tracker's real error can't explain it.** That error was measured with motion sensors. So far shoulder turn, hip height and elbow height pass. See [form-rules.md](form-rules.md#which-fixes-can-be-sure).
- **Whether a measurement is clear never depends on its value.** Otherwise the history would count only the good shots, or only the bad ones.
- **Sample shots are made up, but go through the real form checks.** So the sample pages show what a real report will look like.
- **Sample data is made up and says so on every page.** It leaves the history as soon as a real result exists.
- **One palette, with one meaning per colour.** It comes from the colours a padel court may have, and a test keeps other colours out. See [design.md](design.md).
- **What a report shows is kept in its address.** Going back from a shot returns to the same list, fix and shot.
- **`web/src/core` is kept free of React and the browser page**, so the mobile app can use it as it is.
- **Not built yet:** the analysis itself, a job queue, accounts, hosting, resumable uploads and reference clips of top players.
