# Form rules

The rules for the first shots: forehand and backhand, also after the back glass, and the bandeja. They run from most to least important. That order is a judgement, based on how often coaching guides name the fault.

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

Hitting in front of the body belongs in both lists. It is left out because the back camera can't judge it, and the two studies that measured it disagree.

## Where the ranges come from

They are calculated from 217 shots by near players in two 2022 professional finals: 90 forehands, 75 backhands and 52 bandejas. The labels are from [PadelTracker100](https://zenodo.org/records/14653706) (Bada-Nerín and others, CC BY 4.0). `backend/reference/padeltracker100.py` measures them with the same code that measures the app's players.

- Lengths are for a player 1.80 m tall, and grow or shrink with the player's height.
- The labels do not separate bandejas from víboras, or mark shots after the glass.
- Contact height at the low end is moved down 10 cm, because serves in the finals read about that much too high.
- **Shoulder turn differs from the first research.** That could not tell a turn of 60° from one of 120°, and so read low. These players turn past side-on in most bandejas.

## How often a professional would get a fix

A fix needs the same fault in at least two shots and in a third of them. In random sets of 8 of the professional shots, that gives a fix in about one set in ten or fewer, for each shot type. In sets of 5 it is up to one in five, so short clips are less reliable.

## How accurate the measurements are

Tested on 2026-12-24 on made-up players whose true form and height are known, with 450 shots, cameras 1.5 to 7 m behind the glass and 2.5 to 4.8 m high, and body points 2 cm off. Nine in ten clear readings were within:

| Measurement | Error | Clear in |
|---|---|---|
| Shoulder turn | 4 to 8° | 82 to 92% of shots |
| Hip height, forehand and backhand | 8% | 80% |
| Foot planted | 0.06 to 0.14 s | all |
| Ball distance to the side | 0.20 m | 53% of forehands, 59% of backhands, 95% of bandejas |
| Contact height, bandeja | 14 cm, mostly too high | 91% |
| Backswing height, forehand and backhand | 3 to 9 cm | 80% |
| Elbow height, bandeja | 5 cm | 95% |
| Free hand height, bandeja | 12 cm, mostly too high | 95% |
| Movement after the shot | 0.09 m | all |
| Ball direction | 2° | nearly all |

These errors leave out what a real tracker gets wrong, so they are the best case. What they show about filming:

- **Height and depth get mixed up when the camera looks down steeply.** Close to the glass and high up is the worst place. Further back is better.
- **Ball height and contact height of a forehand or backhand are usually "not sure".** The ball is hit in front of the body, which makes it look up to 30 cm higher.
- **In a backhand, everything about the ball except its direction is "not sure".** The made-up ball above was never hidden, but on real video the body can hide it. In a first look at 8 real hits, the tracker did not see the ball in either backhand and marked something else, without a warning. One mark was on the player's own belt, 0.27 m from the racket hand, where a real ball could be.
- **A ball mark more than 0.7 m from the nearest hand is "not sure", and past 1.2 m it is left out.** In all 217 professional shots it was within 0.67 m. The other wrong mark was on the partner's face, 5.5 m away.
- **If the ball is clearly nearer to the free hand, the arms are "not sure".** The tracker sometimes swaps left and right when the player is side-on, for up to a tenth of a second. It did in 2 of the 8 hits. Shoulder turn and hip height were still right there. A swap can hide a low elbow in a bandeja, but not invent one, because the other elbow is higher.
- **A turn towards the camera's side is "not sure"** when the player is far to one side. The shoulders first look wider, so a small turn can't be told from none.
- **The elbow angle is always "not sure".** An elbow that bends towards the camera looks straight.

## Before a fix can be called sure

1. Measure the tracking error on real videos from behind the court.
2. Move each limit outside the professional range by at least that error.
3. Add the measurement to `CHECKED` in `rules.py`.
