# Coffeeworlds

Coffeeworlds is a 2D sidescrolling shooter built with Pygame. It supports
networked multiplayer, several weapons, capture-the-flag gameplay, and
freehand-drawn maps whose pixel colours provide collision detection.

<p align="center">
  <img src="screenshot.png" alt="Coffeeworlds gameplay screenshot" width="720">
</p>

## Features

- Walking, jumping, grappling, and shooting
- Pistol, cannon, laser, saber, and suicide clone weapons
- Scalable players and gameplay
- Pixel-colour collision detection for freehand-drawn maps
- Physics based on forces and absolute velocities
- Hearts for gaining additional health
- Mastermind networking for multiple players
- Capture-the-flag mode
- Destroyable environments
- Health and points represented by a colour scheme
- Sound effects

## Requirements

- Python
- Pygame CE

Install the dependencies with pip:

```bash
python -m pip install pygame-ce
```

## Running the Game

Start the server:

```bash
python server.py
```

Then start a client:

```bash
python main.py
```

The server listens on `localhost:6317` by default. To play over a network,
update the connection address in `connection_client_server.py` to point to
the server host.

### Running in the Browser (WebAssembly)

Install the optional web dependency (`pygbag`):

```bash
python -m pip install ".[web]"
```

Run a local web build and dev server:

```bash
python -m pygbag .
```

To build the static web bundle without starting a server (output goes to `build/web/`):

```bash
python -m pygbag --build .
```

## Controls

| Key or input  | Action                  |
|---------------|-------------------------|
| `A`, `D`      | Move left and right     |
| `W`, `S`      | Scale                   |
| `Space`       | Jump                    |
| Mouse         | Aim the gun             |
| Left click    | Fire                    |
| Right click   | Fire the grappling hook |
| Middle scroll | Change weapon           |
| `R`           | Reset position          |
| `Q`           | Quit                    |
| `F`           | Toggle fullscreen       |

## Things to Try

- Blurring
- Experimental AI bots
- Multiple maps
- Different sounds
- Alternative colour schemes

## Credits

- [Teeworlds](http://www.teeworlds.com/)
- [Mastermind](http://www.pygame.org/project/859/?release_id=1507) - Networking

Map credits are available in [`data/CREDITS`](data/CREDITS).
