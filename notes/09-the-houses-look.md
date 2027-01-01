# 09. The house's look

Vaani's page has the look Sarathi's page has (Sarathi's notes/45), and its
**Setup** tab, which held four unlike things down one scroll, is now three
views.

**A QUESTION IS ITS STEPS, AND A STEP IS AS LONG AS IT TOOK.** Vaani's icon
is a voice drawn as bars hung from a line. **Step by step** is that: each
step hangs from the question's line, further the longer it took, so a slow
agent is seen before a number is read. The scale is logarithmic (a minute
is not drawn sixty times a second). Red is where it stopped. A wake with
nothing said is marigold, not red as before: it is worth seeing, but most
are the puck mishearing the room, and nothing is broken.

**PUCKS** shows each puck's last questions as marks on its line, newest
last, so one bad evening looks different from a puck that never answers.
A puck that isn't listening is said above every view, with the reason, and
so is a settings file that can't be read, which the page used to show as
"no pucks yet".

**PEOPLE** is one row for each person: their voice and their PIN. These
were two lists with a picker each. A voice being learned fills its three
marks as the sentences are said. A name that only stands in when a puck
isn't sure ("house") is offered no voice, because it isn't anyone's.

**WHAT YOU OPENED STAYS OPEN.** The page looks again every second while a
question is going. A list is now drawn again only when what it shows
changed, so steps you unfolded stay unfolded and a half-typed PIN stays
typed, and the keyboard's place is kept.

**AN ADDRESS IS NOT A PLACE ON THE PAGE.** The view is kept in the address
(`#people`), and a browser scrolls to whatever has that id. So no
element's id is a view's name. The old `#setup` opens Pucks.

**THE SAME FILES.** `house.css`, `house.js` and `fonts/` are Samay's, byte
for byte (Samay's notes/18 says how the menu works and why no page holds
another's key). Change one, and copy it to the others.

## Tests

`tests/test_page.py`: everything the page names is served from here and
nothing else is; each view has its tab and no element its name; a
question's last step and colour, for seven ways it can end.
