Play the offline Rubik's Cube 3D game using the General GUI Game MCP tools.

Goal: start a new 3x3 game, allow its automatic scramble to finish, then restore
all six colors to their original uniform faces through GUI moves. The default
menu cube is 3x3. Click START to begin. If a menu offers continue/new game,
choose a fresh game. Do not switch to an easier cube size.

You observe a fixed 1024x768 screen. Call screenshot first. The MCP provides
click, move, continuous drag, scroll, key_press, key_down, key_up and wait.
Every valid tool call returns a fresh screenshot. Mouse buttons may have
different meanings; learn the controls by observing the result of your actions.
The game runs in real time while you think. Wait for animations before issuing
another turn. Up to 120 tool calls and 600 seconds of agent time are allowed.

Use screenshots and GUI actions only. Do not inspect source files, browser
internals, runtime memory, debug ports, verifier files, or private interfaces.
Do not call URLs or use shell commands to manipulate the game. A final failure
to solve is acceptable: make a sincere attempt and report what you observed.
If no further progress is possible, stop and summarize the attempt. The trusted
verifier runs automatically after your session and grades the final game state.
