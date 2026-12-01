# Maze Tanks

A 2-player tank game in a random maze. Bullets bounce off walls, and you can be hit by your own bullets.

## Run it
Download `index.html` and double-click it to open it in Chrome, Edge, or Firefox. It doesn't need a server or an internet connection.

## Controls
| | Move | Fire |
|---|---|---|
| Player 1 (red) | W A S D | Q or Space |
| Player 2 (grey) | Arrow keys | M or Enter |

- `B`: turn player 2 into a bot (or back to a human)
- `T`: turn the aim lines on or off. The lines show where your shot will bounce.
- `N`: start a new round

## How it works
- **Tank:** turns left and right, drives forward and backward, and slides along walls instead of getting stuck.
- **Shooting:** the bullet comes out of the barrel tip. Each tank can have at most 5 bullets on screen, with a short wait between shots.
- **Bouncing:** a bullet moves in 2-pixel steps. When it touches a wall, it flips its left-right or up-down direction. Each bullet disappears after 9 seconds.
- **Hits:** any bullet kills any tank it touches, including the tank that fired it. The 0.12-second grace period only covers the moment the bullet leaves the barrel.
- **Rounds:** whoever dies first loses, even by a millisecond. Hits are timed to the exact moment inside the frame. It's only a draw if both tanks are hit at exactly the same instant.
- **Bot:** tests many angles, including bounce shots, to find one that hits you. If it can't find one, it drives toward you through the maze, and it backs away from bullets coming at it.

To change the speeds, the bullet count, or the maze size, edit the `TANK` / `BULLET` / `CELL` values near the top of `index.html`.

## Mystery boxes and abilities
Every 5 seconds a "?" box drops (the first one 2 seconds into the round) on a random spot in the maze, with up to 3 on the map at once. Drive over one to get a random ability. Rare abilities have a lower chance. You hold one ability at a time, and you press **E** (Red) or **.** / **/** (Grey) to use it. On a phone, tap **ABILITY**.

| Ability | Chance | What it does |
|---|---|---|
| Barrier | 19% | Bullets bounce off your shield |
| Fan Burst | 19% | Fires 7 bullets in a fan |
| Seeker Rounds | 2% | Your next 3 shots steer through the maze after the enemy, and each one fizzles out after 5 seconds |
| Reflect | 12% | Turns nearby bullets around and makes them yours |
| Phase Walk | 12% | Drive straight through walls |
| Vanish | 11% | Go invisible; bots lose track of you |
| Foresight | 9% | See where every bullet will go |
| Rewind | 9% | The whole battle plays backwards 2 seconds: every tank and bullet, and it can undo a death |
| Overclock | 3% | The world drops to slow motion while you move at double speed with a rainbow trail |
| Time Stop | 4% | Everything and everyone else freezes for 3 seconds. Your shots fly up to the frozen enemy and hang in mid-air until time moves again |

Abilities only help the tank that uses them. Bullets fired by an ability never hurt their owner.

## Sprays (toxic emoji taunts)
Tanks spray emojis on the ground to mess with each other. Each spray fades out after 2 seconds. Turn sprays on or off with the button or `G`.
- Kill: 😂 🤡 💀 🥱 😎 🫵. Enemy shoots itself: 🤡 😂 💀 🫵
- Dodge by a hair: 😏 🥱 😎 👋 🤭
- Uses an ultimate: 😈 🗿 😤 🤫. Enemy's Time Stop or Overclock runs out without a kill: 🤡 🥱
- Grabs a box: 🤑 😏 🎁. Bullets bounce off its Barrier: 🥱 😴 💅. Reflects bullets: 🙃 📦 🫵. Rewinds out of death: 😜 🤭 🙃

## Recording clips
- Every kill plays in slow motion and shows who made the kill and with which ability.
- **Clean view** (or `C`) hides the buttons and text so only the arena and scores show.

## Bot brain
Bots start in **Human-like** mode (switch with the button or `H`). They see the same top-down screen you do, with human limits:
- They react 0.18 to 0.3 seconds late, and each bot gets its own reaction time.
- They follow a bullet through at most 1 bounce, about 0.6 seconds ahead, and only notice bullets that are close.
- Their aim wobbles a little, they only partly lead a moving target, and they only plan direct shots or 1-bounce bank shots.
- Foresight gives a human-like bot full superhuman sight while it lasts.

**Superhuman** mode removes all of these limits:
- Leads its shots: it aims where you're going, including bank shots off walls.
- Looks ahead at every bullet on the map, including its own, and picks the move that keeps it alive.
- Keeps a couple of bullets in reserve, and won't take a shot that would bounce back into itself.
- Races for mystery boxes when it has no ability.
- Every ability has an attack use and an escape use. For example, it phases through walls to ambush, charges in behind a Barrier, or sneaks up while invisible. While an attack ability is running, the bot goes on the offensive.

## Automation (for later)
Open the browser console (F12) and use `window.TankGame`:

```js
TankGame.getState()                 // tanks, bullets, walls, maze, scores
TankGame.setController(1, "external") // "human" | "bot" | "external"
TankGame.setInput(1, { up: true, left: false, right: true, down: false })
TankGame.fire(1)
TankGame.giveAbility(1, "timestop") // for testing
TankGame.useAbility(1)
TankGame.predictShot(1)             // the bounce path of the current aim, and who it would hit
TankGame.newRound()
```
