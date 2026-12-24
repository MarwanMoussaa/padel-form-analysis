# Tracking

`ml/tracker` turns a video into one file: where each player stands, their body points and the ball, in every frame. `backend/app/tracks.py` describes that file.

## How it works

1. **Court.** The camera's position, zoom and lens are worked out from points marked on the court. The camera must not move. Finding the court without marks is still to build.
2. **Players.** RF-DETR finds the people in each frame. A padel court always holds the same four, so the tracker keeps four places and decides who fills which, from how they moved and what they wear. From a low camera the net hides the legs of the far pair, so their place on the court is then left empty.
3. **Body.** Each player is cut out, enlarged, and given 17 body points by RF-DETR Keypoint.
4. **Left and right.** Seen from behind, that model swaps a player's sides in about a quarter of the frames. `sides.py` puts them back, because nobody turns around in a sixtieth of a second, and because a player whose eyes can't be seen has their back to the camera.
5. **Ball.** A network looks at eight frames at once and marks bright spots where the ball may be. A bright spot counts by itself. A faint one counts when it lies on a path that moves like a ball. Marks on a player's head, and faint ones on the trunk, are left out, because that is what the network marks when the body hides the ball. Gaps of up to 0.2 seconds are filled along the ball's path, and marked as filled.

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

**Left and right.** After the repair, the sides are still wrong in 1% of frames at the hips and legs and 4 to 6% at the arms. This is worse where it matters: at 2 of the 8 hits checked in the phone video, both with the player side-on, the arms were swapped at contact. Making the shoulders agree with the hips did not help.

**Feet.** From a low camera behind the court, planted feet are recognised in 91% of frames, but 73% of the foot movement that is missed goes towards or away from the camera. Steadying the ankles helped little, so foot timing needs a side view.

**Ball.** Measured with weights that have only seen badminton. Training on the women's final did not improve on them: on the men's final, which neither had seen, the trained weights found 86% of the labelled balls and these 88%. So the trained ones are not used.

- On 4,000 frames of the men's final it found 88% of the labelled balls within 15 pixels, and marked something else in 2% of them. The labels miss some balls that can be seen, so marks without a label were not counted as wrong.
- On one minute of the phone video it marked a ball in half of the frames. Nobody has labelled that video, so the share of balls it misses is not known.
- At 8 hits in that minute, the mark was on the ball or within about 13 cm of it at 6. At the other 2, both backhands, the body hid the ball. The mark was wrong there at first, on a face and on a belt. After marks on heads and trunks were ruled out, one is flagged as filled in and the other is left empty. That rule was made from these same two hits, so they don't show that it works on other video.
- How bright a spot is does not tell a right mark from a wrong one at the moment of contact.

**Not known yet:** other players, clothes, courts and light; the error during fast swings alone; feet, as the model has no heels or toes.
