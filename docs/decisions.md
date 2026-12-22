# Decisions

- **Web first, mobile later.** Analysis runs on the server behind an HTTP API, so a mobile app can reuse it.
- **Tools live in the project folder.** Python, Node, ffmpeg and their caches sit in `.tools/` on D:, because C: is nearly full. Nothing is added to the system PATH.
- **Footage, datasets and weights stay out of git.** The videos show other people, and the files are large.
- **Accuracy before features.** Each analysis stage is measured on held-out footage before the next one relies on it.
- **Planned, not set up yet:** PostgreSQL, video storage and a GPU job queue.
