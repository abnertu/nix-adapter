# Plan and converge the README example as root in a disposable container. Run it through
# record.py, which supplies the output and the session that the hidden line enters.

Set Shell bash
Set FontSize 18
Set Width 1200
Set Height 600
Set Padding 24
Set Theme "TokyoNight"
Set TypingSpeed 60ms
Set WaitPattern /^\$\s*$/
Set WaitTimeout 1m

Hide
Type 'source "$NIX_ADAPTER_DEMO_ENTER"'
Enter
Wait
Type "clear"
Enter
Wait
Show

Type "cat motd.py manifest.json"
Enter
Wait
Sleep 2500ms

Type "python motd.py manifest.json plan --color"
Enter
Wait
Sleep 1200ms

Type "python motd.py manifest.json converge"
Enter
Wait
Sleep 600ms

Type "python motd.py manifest.json plan --color"
Enter
Wait
Sleep 1500ms

Type "cat /etc/motd"
Enter
Wait
Sleep 2s
