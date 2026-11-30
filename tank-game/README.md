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
- **Rounds:** when only one tank is left, it gets a point and a new maze is made.
- **Bot:** tests many angles, including bounce shots, to find one that hits you. If it can't find one, it drives toward you through the maze, and it backs away from bullets coming at it.

To change the speeds, the bullet count, or the maze size, edit the `TANK` / `BULLET` / `CELL` values near the top of `index.html`.

## Automation (for later)
Open the browser console (F12) and use `window.TankGame`:

```js
TankGame.getState()                 // tanks, bullets, walls, maze, scores
TankGame.setController(1, "external") // "human" | "bot" | "external"
TankGame.setInput(1, { up: true, left: false, right: true, down: false })
TankGame.fire(1)
TankGame.predictShot(1)             // the bounce path of the current aim, and who it would hit
TankGame.newRound()
```
