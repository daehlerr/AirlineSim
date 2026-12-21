# Installing AirlineSim

AirlineSim runs on your own computer and you play it in your web browser. It needs one free program, Python 3 (version 3.8 or newer). Nothing else is installed, and the game writes only inside its own folder.

## 1. Unzip the game

Save the zip you were sent, for example `AirlineSimPy_2026_11_05_build57b.zip`. Right-click it and choose **Extract All** (Windows) or double-click it (Mac, Linux). Put the folder where you like, such as Documents.

## 2. Start it

| Your computer | Do this |
|---|---|
| **Windows 10 or 11** | Double-click **Start AirlineSim (Windows).bat** in the game folder. If Python is missing, the window says so and opens python.org: press **Download Python**, run the installer, tick **Add python.exe to PATH** on its first screen, press **Install Now**, then double-click the starter again. If Windows shows "Windows protected your PC", press **More info**, then **Run anyway**. It also starts from a network folder: ignore the note "UNC paths are not supported"; the folder then shows as a drive such as X:, and saves still go there. |
| **Mac** | Double-click **Start AirlineSim (Mac).command**. The first time, macOS may say it cannot open a file from the internet: right-click (or Control-click) the file, choose **Open**, then **Open** again. If Python is missing, the window opens python.org: install the macOS package, then double-click the starter again. |
| **Linux** (Ubuntu, Debian, Mint and others) | Open a terminal in the game folder and type `sh startAirlineSim.sh`. Python 3 is usually installed already; if not: `sudo apt update && sudo apt install python3`. For faster play also install PyPy: `sudo apt install pypy3` (the starter uses it when it is there). For a faster Flow mode: `sudo apt install g++`, then `python3 tools/build_native.py`. |
| **Windows with WSL** | As for Linux, inside your WSL terminal; open the address it prints in your Windows browser. |

The game opens in your browser at **http://localhost:8000**. If it does not, open that address yourself. Keep the black window (Terminal) open while you play: it is the game. To stop, save your game on the Game page, then close that window (or press Ctrl+C in it).

The first time, it asks which way to play: **Classic** (run an airline by hand, as in the original 1946 game; best for a first game), the **Enhanced Game** (starting positions, regions of the world and policies) or the **Analytical Tool** (every setting and tool). You can change it later under *Utilities, Way to play*.

## 3. Play

Start with **USER_MANUAL.pdf** in the `docs` folder: it shows the screen and plays a first game with you, step by step. **FIRST_YEARS_GUIDE.pdf** then teaches playing by policy. **HOW_IT_WORKS.pdf** explains every rule. **AI_COMPANION.pdf** is written for an AI assistant such as Claude: attach it to a chat and ask the assistant your questions about the game.

## 3a. The faster engine (C++)

The `lib` folder holds a library that plays the game's days 10 to 16 times faster than Python: `libasim.so` for Linux and WSL, `asim.dll` for Windows. Nothing has to be installed; the game uses the library when it is there, and the Settings page says at the top which engine plays. On Windows, check the library once: open a terminal in the game folder and type `python tools\engine_check.py` (Linux and WSL: `python3 tools/engine_check.py`). It takes under a minute and ends with one line saying whether the library plays exactly as Python does. There is no library for a Mac in the zip; on a Mac the game plays in Python. How it works: HOW_IT_WORKS, section 21.

## 4. Updates

Each new build comes as a new zip. Unzip it into a new folder (keep the old one until you are happy). Copy your saved games from the old folder's `saves` folder into the new one, and your own policies from `policies`. A game saved by an older build loads in a newer one.

## 5. A network game (several people, one game)

Since build 75 several people can play one game, each in a browser of their own, on other computers. One computer is the host: it runs the game, and the others open its address.

1. On the host, start the game from a terminal in the game folder: `python3 run.py --network --host 0.0.0.0` (with PyPy: `pypy3 run.py ...`; add `--port 8000` for another port). The window prints **the host's code**: keep it to yourself. It is kept in `saves/netplay.json`, so it stays the same next time (or choose one with `--host-code YOURCODE`).
2. Open the game in the host's browser; it asks for a code: enter the host's code. Set up the game as usual, with a **Human** airline for each person in the Players table, and turn on **Take turns** (Game page), so the clock moves when every airline has pressed **End my turn**.
3. The Game page's box **Network play** lists each human airline's join code and a link to send. Each person opens the link (or the address and types the code) and plays only that airline. The browser remembers the code; **Leave**, in the top bar, forgets it. **New code** gives an airline a new code and the old one stops working.
4. The other computers must reach the host's address and port: on a home network, the host's local address, such as `http://192.168.1.20:8000`; on a cloud server (such as Amazon EC2), its public address, with the port opened to the players' addresses in the server's firewall (EC2: its security group). The game's pages travel unencrypted, so do not reuse a password as a code.

Computer airlines need no seat. Only the host may change the game's setup, start or load a game, save, or move the clock directly.

## If something goes wrong

- **"Port 8000 is already in use"**: another copy of AirlineSim is running. Answer **Y** to use the next free port, or close the other copy.
- **Nothing happens on double-click (Linux)**: use the terminal command above.
- **A red ✖ box in the game**: it says what went wrong and, where it can, how to fix it. Problems are also written to the Log page and to `saves/AirlineSim_log.txt`; send that file with your question.
- Windows (not WSL) plays every airline in one process, so a year of play takes a little longer than on Linux or a Mac.
