UniQloner 1.0.0
Remaster by UniQ. Original project: SakshL/Discord-Server-Cloner by SakshL (NotSaksh).


1. WHAT THIS IS

UniQloner copies the structure of one Discord server into another: roles,
categories, channels, channel permissions, emojis, server name, icon, banner
and server settings. It copies structure only. Messages are not copied,
members are not copied or scraped, and nothing is forwarded or mirrored.


2. WHAT YOU NEED

- Windows 10 or Windows 11, 64-bit.
- A Discord USER token.
- Administrator permission on the destination server.

Nothing else. No Python, no pip, no git, no installer.


3. HOW TO GET YOUR TOKEN

Open Discord in a normal web browser and sign in, for example
https://discord.com/app . Press F12 to open the developer tools, open the
"Application" tab, then "Local Storage", then "https://discord.com". Find the
key named "token" and copy its value. If the value is wrapped in quote marks,
remove the quotes. Keep this value private: it is a full login to your account.

A bot token will NOT work. This tool logs in as a user, and a bot token cannot
read the servers it needs to copy.


4. FIRST RUN

Open this folder in File Explorer, click the address bar at the top, type cmd
and press Enter. A black Command Prompt window opens, already in this folder.

Type this and press Enter to confirm the tool runs:

UniQloner.bat --help

It prints the usage text. Replace --help with --version to see the version
line: "UniQloner 1.0.0 - remaster by UniQ - reference: SakshL".

Do not double-click UniQloner.bat with no arguments. It runs, prints a short
error about a missing command, and the window closes before you can read it.
Nothing breaks; the tool always wants a command.

If Windows SmartScreen appears the first time, click "More info" and then
"Run anyway". This program is not code-signed, so SmartScreen cannot verify
the publisher.

To give the tool your token, copy .env.example to .env (same folder, the name is
just ".env") and paste the token after DISCORD_TOKEN= with no spaces around the
equals sign:

DISCORD_TOKEN=your_token_here

If .env is missing, the tool asks for the token in the window and hides what you
type. Both ways work; the .env file means you only paste it once.


5. THE THREE COMMANDS

Server IDs are long numbers. To copy one: open Discord, go to User Settings,
Advanced, and switch on Developer Mode. Then right-click the server icon and
choose "Copy Server ID".

All commands are typed in a Command Prompt or PowerShell window opened in this
folder, in the form:

UniQloner.bat <command> --source <source server ID> --dest <destination server ID>

Example, check that both servers are visible and print their names:

UniQloner.bat validate --source 123456789012345678 --dest 987654321098765432

Example, print the plan without changing anything:

UniQloner.bat clone --source 123456789012345678 --dest 987654321098765432 --dry-run

Example, wipe the destination and rebuild it:

UniQloner.bat clone --source 123456789012345678 --dest 987654321098765432 --yes


6. THE WARNING

"clone" deletes every role, category, channel and emoji in the DESTINATION
server before it builds the source structure in their place. Messages in the
destination are destroyed along with the channels that held them, and the
deletion cannot be undone.

Run "validate" first. Run "clone --dry-run" second and read the plan. Only then
run "clone" for real. Make sure the destination ID is the server you actually
mean to wipe: the tool cannot tell a test server from a live community.

The account must have Administrator on the destination, and its highest role
must sit above every role it has to delete. Discord refuses to delete roles
above you; those are skipped with a warning.


7. EXIT CODES

0    Success.
1    The run failed, or you answered no at the confirmation prompt.
2    Invalid input, or Discord rejected the token.
3    The account is missing permissions on the destination.
130  You pressed Ctrl+C.


8. LINUX AND MACOS

The Linux and macOS zips hold no .bat file, only the executable named UniQloner.
Open a terminal in the folder where you extracted it, then:

  chmod +x ./UniQloner
  ./UniQloner --help
  ./UniQloner clone --source <source server ID> --dest <destination server ID>

The token goes in a file named .env beside the executable, exactly as in
section 4. Everything in sections 5, 6 and 7 applies unchanged; read
UniQloner.bat as ./UniQloner.


9. WHERE TO REPORT BUGS

https://github.com/uniqlovedb4/UniQloner/issues
