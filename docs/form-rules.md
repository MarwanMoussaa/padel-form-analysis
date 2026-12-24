# Form rules

The rules for the first shots: forehand and backhand, also as a lob or after the back glass, and the bandeja. They run from most to least important. That order is a judgement, based on how often coaching guides name the fault.

- The good ranges are in `backend/app/form/ranges.json`, with the share of professional shots inside each one.
- The tips and the limits where a fix is suggested are in `backend/app/form/rules.py`.

## Forehand and backhand

| # | Rule | Source of the rule |
|---|---|---|
| 1 | Turn side-on early | [LTA](https://ltapadel.org.uk/play/padel-tips-and-techniques/forehands-and-backhands/), [The Padel School](https://thepadelschool.com/post/tips-for-a-better-forehand) |
| 2 | Get low with your legs | [LTA](https://www.ltapadel.org.uk/play/padel-tips-and-techniques/how-to-play-off-the-back-glass-in-padel), [Padel Coach](https://www.padelcoachai.com/blog/how-to-hit-a-padel-backhand/) |
| 3 | Plant a foot before you hit | [Study of elite players](https://www.elsevier.es/es-revista-revista-andaluza-medicina-del-deporte-284-articulo-analisis-espacio-temporal-los-golpes-padel-S1888754615000921) |
| 4 | Keep space between you and the ball | [Tennis Overload](https://tennisoverload.com/padel-forehand-and-backhand-technique/) |
| 5 | Keep the backswing short | [LTA](https://ltapadel.org.uk/play/padel-tips-and-techniques/forehands-and-backhands/) |

## Bandeja

| # | Rule | Source of the rule |
|---|---|---|
| 1 | Turn side-on before you hit | [LTA](https://www.ltapadel.org.uk/play/padel-tips-and-techniques/overheads-bandeja-and-the-smash/), [Raúl Moya](http://monitorpadelalicante.blogspot.com/2013/02/la-bandeja.html) |
| 2 | Stay side-on as you move back | The same |
| 3 | Hit just above head height | [LTA](https://www.ltapadel.org.uk/play/padel-tips-and-techniques/overheads-bandeja-and-the-smash/), [The Padel School](https://thepadelschool.com/resources/padel-tips/the-bandeja-in-padel) |
| 4 | Hit with a long arm | [Study of a world champion](https://ojs.ub.uni-konstanz.de/cpa/article/view/6956) |
| 5 | Hit beside your body, never above your head | [Raúl Moya](http://monitorpadelalicante.blogspot.com/2013/02/la-bandeja.html), [Frikipadel](https://padelfriki.es/los-3-errores-en-tu-bandeja-y-como-corregirlos-hoy/) |
| 6 | Get your elbow up early | [Raúl Moya](http://monitorpadelalicante.blogspot.com/2013/02/la-bandeja.html), [PadelSensation](https://padel-sensation.com/how-to-hit-the-bandeja-in-padel-technique-footwork-and-tactical-guide-2026/) |
| 7 | Point your free hand at the ball | [Raúl Moya](http://monitorpadelalicante.blogspot.com/2013/02/la-bandeja.html), [Padeleria](https://padeleria.com/aprende/golpes/bandeja) |
| 8 | Go back to the net | [LTA](https://www.ltapadel.org.uk/play/padel-tips-and-techniques/overheads-bandeja-and-the-smash/) |

## One range per kind of shot

Shots that look alike do not all have the same good form, so each kind learns from its own professional shots:

| Shot | Learns from | Shoulder turn | Tip below |
|---|---|---|---|
| Forehand, forehand lob | 40 direct forehands | 50° or more | 40° |
| Forehand off the glass | 39 forehands after the back glass | 110° or more | 70° |
| Backhand, backhand lob | 47 direct backhands | 70° or more | 55° |
| Backhand off the glass | 19 backhands after the back glass | 125° or more | 70° |

- **After the back glass, professionals turn 55 to 60° further.** None of the 39 forehands after it had a turn below 90°, and only 3 of the 40 direct ones had more. With one range for both, a direct forehand had to reach 60°, which 4 in 10 of the professionals' own do not, and a player who hardly turned after the glass was told it was fine.
- **After the side glass only, they turn as for a direct shot.** Those 9 shots count as direct.
- **A lob shares the ranges of the direct shot**, as the body does the same. One thing differs: in a backhand lob, professionals keep the ball further away, so that distance comes from 37 backhand lobs.
- **Volleys are left out.** The dataset calls them forehands and backhands, and 17 of them were in the ranges before.
- **The tip for a direct forehand starts at 40° instead of 45°.** The range now starts at 50°, and the tracker can be 10° off, so a tip at 45° could no longer be sure.
- The app has to know the kind of shot to use this. Finding it on real videos is not built yet.

Hitting in front of the body belongs in both lists. It is left out because the back camera can't judge it, and the two studies that measured it disagree.

## Where the ranges come from

They are calculated from 197 of 219 measured shots by near players in two 2022 professional finals: 79 forehands, 66 backhands and 52 bandejas. The other 22 are 17 volleys and 5 shots whose ball was not seen well enough to tell. The labels are from [PadelTracker100](https://zenodo.org/records/14653706) (Bada-Nerín and others, CC BY 4.0). `backend/reference/padeltracker100.py` measures them with the same code that measures the app's players.

- Lengths are for a player 1.80 m tall, and grow or shrink with the player's height.
- The labels do not separate bandejas from víboras.
- **They do not mark lobs, volleys or shots after the glass either, so the script works those out from the ball.** Its path turns sharply at each touch of the floor or the glass. No touch on the player's side is a volley, and one is a direct shot. A second one is the back glass, or the side glass if it mostly turns the ball sideways. A lob is a ball that climbs high in the picture in the first second.
- **That was checked by eye on 57 of the 87 forehands and backhands in the women's final.** The method was corrected along the way until all 57 were right. In an earlier round, 24 shots picked after the main rules were set were all right at once. None were checked in the men's final.
- **Every sixth picture in both videos repeats the one before.** They were filmed at 25 pictures a second and stored at 30. The repeats are left out, as they make movements look slower and stop-and-go.
- They do not mark the moment of contact either. It is taken as the frame in which the ball is closest to the racket hand. The other hand does not count, because it points at the ball before a forehand. In a forehand or backhand, the ball can pass close to the hand just before or after the hit. If it turns much more sharply within four frames of that point, that frame is taken instead.
- **The moment was checked by eye on 133 hits of the match videos.** It was within 2 frames (0.07 seconds) in 132 of them. 30 of those were picked after the method was final, and judged without seeing its answer. All 30 were within 2 frames. The one miss is corrected by hand, in `BY_EYE`.
- 114 of the 219 shots are among those 133. The other 105 have not been looked at.
- Eight more forehands are left out, because the ball is on the far side of the hips. On video, at least three are backhands with the wrong label. At least two are real forehands, hit while the player faces the side or back wall, which the back camera can't place. With all eight, only the shoulder turn of a direct forehand would move, by one step.
- Other labels can be wrong too. One measured forehand (men's final, frame 17607) is hit above the head. It is one of the 5 unclear shots, so it is not in a range.
- The shoulder turn of a direct forehand sits near the edge between two steps. A quarter of the shots turn less than 51.9°, and from 52.5° the range starts at 55° instead of 50°. A few shots more or less can move it.
- Few shots are behind some ranges, only 19 for a backhand after the back glass. They can move by a step or two when more shots are added.
- Contact height at the low end is moved down 10 cm, because serves in the finals read about that much too high.
- **Shoulder turn differs from the first research.** That could not tell a turn of 60° from one of 120°, and so read low. These players turn past side-on in most bandejas.

## How often a professional would get a fix

A fix needs the same fault in at least two shots and in a third of them. In random sets of 8 of the professional shots, that gives a fix in 7% of the sets for bandejas, and in 1% or fewer for the other shots. In sets of 5 it is up to 17% and 8%, so short clips are less reliable.

## How accurate the measurements are

Tested on 2026-12-24 on made-up players whose true form and height are known, with 450 shots, cameras 1.5 to 7 m behind the glass and 2.5 to 4.8 m high, and body points 2 cm off. Nine in ten clear readings were within:

| Measurement | Error | Clear in |
|---|---|---|
| Shoulder turn | 4 to 8° | 82 to 92% of shots |
| Hip height, forehand and backhand | 8% | 80% |
| Foot planted | 0.06 to 0.14 s | none, because real tracking is worse |
| Ball distance to the side | 0.20 m | 53% of forehands, 59% of backhands, 95% of bandejas |
| Contact height, bandeja | 14 cm, mostly too high | 91% |
| Backswing height, forehand and backhand | 3 to 9 cm | 80% |
| Elbow height, bandeja | 5 cm | 95% |
| Free hand height, bandeja | 12 cm, mostly too high | 95% |
| Movement after the shot | 0.09 m | all |
| Ball direction | 2° | nearly all |

These errors leave out most of what a real tracker gets wrong, so they are the best case. The real errors are [below](#which-fixes-can-be-sure). What these show about filming:

- **Height and depth get mixed up when the camera looks down steeply.** Close to the glass and high up is the worst place. Further back is better.
- **Ball height and contact height of a forehand or backhand are usually "not sure".** The ball is hit in front of the body, which makes it look up to 30 cm higher.
- **In a backhand, everything about the ball except its direction is "not sure".** The made-up ball above was never hidden, but on real video the body can hide it. In a first look at 8 real hits, the tracker did not see the ball in either backhand and marked something else, without a warning. One mark was on the player's own belt, 0.27 m from the racket hand, where a real ball could be.
- **A ball mark more than 0.7 m from the nearest hand is "not sure", and past 1.2 m it is left out.** In all 219 professional shots it was within 0.67 m. The other wrong mark was on the partner's face, 5.5 m away.
- **If the ball is clearly nearer to the free hand, everything about the arms and the ball is "not sure".** None of the 219 professional shots looks like this at contact. There are two causes. The tracker sometimes swaps left and right when the player is side-on, for up to a tenth of a second. It did in 2 of the 8 hits, and shoulder turn and hip height were still right there. Or the moment is too early, and the free hand is still pointing at the ball. A swap can hide a low elbow in a bandeja, but not invent one, because the other elbow is higher.
- **A turn towards the camera's side is "not sure"** when the player is far to one side. The shoulders first look wider, so a small turn can't be told from none.
- **The elbow angle is always "not sure".** An elbow that bends towards the camera looks straight.
- **Foot planted is always "not sure".** Tracked feet jitter, and one jump restarts the count. From behind, steps towards or away from the camera are also hard to see.
- **Wrists need a confidence of 0.9**, where other points need 0.5. Below that, one in ten is 24 cm off or more.

## Which fixes can be sure

Two things must hold, and a test checks both:

1. The limit lies further outside the good range than the tracker may push a reading, 19 times in 20.
2. A professional would rarely get the fix: less than 1 time in 20, from five shots.

| Measurement | Room | Tracker may push it | A professional misses it | Fix can be sure |
|---|---|---|---|---|
| Shoulder turn | 10 to 15°, after the back glass 40 to 55° | 8°, or 10° in the simulation | 0 to 2% of shots | **Yes** |
| Hip height, forehand and backhand | 7% | 6.5%, with 1% for the difference in the hip point below | 2 to 5% | **Yes** |
| Elbow height, bandeja | 10 cm | 5 cm, or 9 cm in the simulation | 0% | **Yes** |
| Movement after the bandeja | 0.95 m | 0.4 m | 13% | No. Professionals often stay back too |
| Turn while moving back | 15° | 9 to 30° | 7% | No |
| Foot planted | 0.18 to 0.28 s | up to 0.8 s | 0 to 7% | No. A side view could settle it |
| Backswing height | 5 cm | 20 to 28 cm | 0 to 5% | No. The sensors are weak at the wrist too |
| Free hand height, bandeja | 5 cm | 6 to 12 cm | 0% | No |
| Elbow angle, bandeja | 10° | Not known | 4% | No. The back camera can't judge it |
| Ball distance, contact height | 0.15 to 0.55 m, 15 cm | Not known | 0 to 7% | No. The ball tracker has not been measured yet |

A fix is still "not sure" when the shot type is, or when too few of its shots were seen clearly. To make enough room, three limits moved: the shoulder turn in a bandeja from 60° to 55° and in a direct forehand from 45° to 40°, and the hip height from 90% to 92%.

**Where these numbers come from.** On 2026-12-24 the tracker was compared with motion sensors worn by an amateur in PadelVic, over two minutes filmed from 3.7 m behind the glass at a height of 1.45 m. `backend/reference/sensor_check.py` does the comparison. The same errors were also put through the made-up players, and the table takes the worse result.

**What they do not cover:**

- They assume that the moment of contact is right. Finding it on real videos is not built yet. In the professional shots, a moment up to a tenth of a second off does not matter for these three: at most 5% of shots miss a limit either way. At 0.3 seconds it is up to 11%. So shot detection has to stay within a tenth of a second, and has to use the racket hand.
- It is one right-handed player and one camera. Only 13 clear moments showed a backhand turn, so that rule leans on the forehand and the simulation.
- The sensors were lined up with the tracked points, two seconds at a time. An error that turns the whole body for that long would not show.
- The sensors place the hips 8 to 10% higher than the tracker does. The professional labels agree with the tracker, to within 2%, so that difference was taken out.
- The limits are still estimates of what is worth fixing. Being sure means that the fault was really there.

To add a measurement, run the comparison again with the new tracker, move the limit if needed, and add it to `CHECKED` in `rules.py`.
