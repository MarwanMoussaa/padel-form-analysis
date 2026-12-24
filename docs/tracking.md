# Tracking

`ml/tracker` turns a video into one file: where each player stands, their body points and the ball, in every frame. `backend/app/tracks.py` describes that file.

## How it works

1. **Court.** The camera's position, zoom and lens are worked out from points marked on the court. The camera must not move. Finding the court without marks is still to build.
2. **Players.** RF-DETR finds the people in each frame. A padel court always holds the same four, so the tracker keeps four places and decides who fills which, from how they moved and what they wear. From a low camera the net hides the legs of the far pair, so their place on the court is then left empty.
3. **Body.** Each player is cut out, enlarged, and given 17 body points by RF-DETR Keypoint.
4. **Left and right.** Seen from behind, that model swaps a player's sides in about a quarter of the frames. `sides.py` puts them back, because nobody turns around in a sixtieth of a second, and because a player whose eyes can't be seen has their back to the camera.
5. **Ball.** A network looks at eight frames at once and marks the ball in each. Gaps of up to 0.2 seconds are filled along the ball's path, and marked as filled.

A gap is left empty when a player can't be seen. Nothing about a body is guessed.

## Accuracy

Measured on 2026-12-24.

**Camera.** For a phone behind the back glass, the marks put the camera 1.45 m high, which is the height its owners give. Heights that were not used, the tops of the back glass and the mesh, came out within 7 cm.

**Players.** Over two minutes of that phone video, the near players were followed in 91 to 100% of the frames and the far players in 83 to 100%. The gaps checked by eye were players hidden behind a partner or a post. On a 13-second professional clip nobody was mixed up.

**Body points.** One near player wore motion sensors. This is the distance between the tracked and the captured joint, across the picture, over one minute at 60 frames a second that played no part in choosing any setting:

| Joint | Middle case | 9 in 10 within | Model is over 90% sure |
|---|---|---|---|
| Shoulder | 4 cm | 7 cm | 96% |
| Elbow | 7 cm | 12 cm | 77% |
| Wrist | 9 cm | 19 cm | 59% |
| Hip | 7 cm | 10 cm | 99% |
| Knee | 3 cm | 6 cm | 98% |
| Ankle | 3 cm | 7 cm | 91% |

- These include the sensors' own error, which is most of it at the arms. On 25 elbows and wrists marked by hand, the tracker was 2 and 3 cm off and the sensors 8 and 6 cm. The hip is a steady difference in where the joint is placed.
- Wrists and elbows are clearly better when the model is over 90% sure, and no better at 80% than at 40%.
- RTMPose, which can't be released, did about as well on the same video.

**Not known yet:** other players, clothes, courts and light; the error during fast swings alone; feet, as the model has no heels or toes.
