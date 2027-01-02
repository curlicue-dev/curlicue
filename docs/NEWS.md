# What is new

The newest version comes first. Curlicue shows this after an update, and under Settings.

## 1.53.27

- **A microphone that another program is using gets the right message.** Curlicue said that there was no microphone.
- A graphics card that was taken out of the PC, or switched off, no longer counts. After an upgrade, Curlicue could plan with the memory of the old card, because Windows keeps remembering it.

## 1.53.26

- **Chat says why an answer was stopped.** When a model says the same thing again and again, Curlicue stops it, and now tells you so. If it only writes one sign, such as @@@@, it says that the model does not work with your graphics card and what to do about it.

## 1.53.25

- **Old files in other languages are read right.** Text files and rich text from older Russian, Polish or Japanese programs came out as rubbish, and Curlicue now reads them in the letters that your computer uses.
- **Files written by PowerShell and Notepad in two bytes a letter open as text.** Agent, Code and Computer took them for pictures. They also stay the same kind of file when they are changed.
- **A short timer on the phone works on a slow connection.** If it was over before it reached your PC, it was refused. Now it rings at once.

## 1.53.24

- **Long chats get a longer memory by themselves.** When a chat fills up and your computer passed the test for a longer memory under Models, Curlicue gives the model more room and goes on in the same chat. It takes a few seconds. A summary in a new part comes only when there is no more room to give. If you chose a size yourself, it stays as you chose it.
- **Chats full of numbers or code keep their beginning.** Such text takes more room than it looks, and the oldest part was left out although the computer could have given the model more room.
- **Changing away from a small model is up to 15 seconds quicker.** Curlicue waited for graphics memory that such a model never had.

## 1.53.23

- **A full chat goes on by itself.** Your next message moves to a new part with a summary of the old one. The old part stays as it is, and if the summary fails, your message is kept.
- **Links in answers work even when they stand alone**, such as https://curlicue.dev. Before, only links with a name could be clicked.
- **Reading web pages:** papers on arXiv are read from their web page when there is one. When a page cannot be read because it is a PDF, is built by scripts or does not let programs in, Curlicue says so and what you can do.
- **Agent:** very long output of a program is folded where it repeats, and errors in the middle of it are no longer cut away.

## 1.53.22

### Fixed

- **Voice works when your Windows name has letters like ö, И or 李.** Such a name stands in the path of every file, and the programs that listen and speak could not open it. Recordings are not written to the drive at all any more.
- **Computer starts for users whose Windows name has such letters.** Before, it said that Windows does not allow it.
- **Uninstalling removes the shortcut** for names with letters like И too.
- **Files with many identical rows are copied to the end.** The protection against endless answers used to stop after about fifty. Real loops are still stopped.
- **Thinking that only counts upwards is stopped too**, such as the same sentence again and again with the next number in it.
- **Older NVIDIA cards get the build that still supports them.** That covers more cards now, such as the GTX 750 Ti, 940MX and Tesla P40. A Tesla card beside an Intel chip is no longer offered the build for Intel.
- **Older AMD and Intel chips are no longer offered a build that cannot use them**, such as the RX 580, Vega and UHD 620. They keep the usual one, which works.
- **Laptops with a small graphics card beside the built-in one** no longer try to put a whole model on the small card.
- **Models says when no graphics chip can be used.** With a missing or very old driver, the processor did all the work, and nothing told you why it was slow. Now it says so and links the driver.
- **A full graphics card is recognised in more cases**, so that the message says what helps.

## 1.53.21

### Fixed

- **Chats, lists and settings survive a power cut better.** Curlicue now waits until the new text is really on the drive before it lets go of the old one. Without that, a power cut could leave an empty file.
- **Tuning says it when the faster settings read slower.** Some settings answer faster and read long texts slower. Now the result tells you, so that you can choose.

## 1.53.20

### Fixed

- **Topics, saved prompts, planned tasks, connectors and linked phones are safer.** When another program, such as a virus scanner, had one of these lists for about a second, Curlicue took it for empty, and the next change replaced the whole list. Now it says that the list is in use, and changes nothing.
- **A damaged list is laid aside** and no longer written over.
- **On a full drive**, a planned task or a connector that could not be saved is not half there any more, and a deleted task does not come back. Half a song or 3D model is no longer shown as a finished one.

## 1.53.19

### Fixed

- **Wide tables stay readable.** In a small window their words were broken into pieces, and on a phone one letter stood in each line. Now the words stay whole, and the table can be moved sideways.
- **Narrow windows and phones.** The buttons under the text box stay in one line, the state of a job is shortened properly, and on a narrow phone the name of the model has room.
- **The note "needs you" goes away** when you open that section yourself. It lay over the buttons for ten seconds.

## 1.53.18

### Fixed

- **The Agent no longer plans for ever.** With some models it made a good plan, got no usable answer when it asked for more exact steps, threw the plan away and began again, without an end. Now it goes on with the plan that it has. And when a model gives no usable answer to the same question again and again, the job stops and says so, whatever went well in between.
- **Models that cannot switch off their thinking** used up all their room for thoughts, and the answer was empty. They now get a limit, so that there is room for the answer.
- **When Windows has too little memory to promise,** the message no longer names numbers that say the model would have fitted.

## 1.53.17

### Better

- **Sections open all at once.** When you changed to Code, Computer, Tasks or Models, parts came in late and pushed the rest around. Now each section shows at once what it will show, and only what is new is added.
- **Small windows.** In a low window the list of chats gets its room back, and nothing lies on top of anything else. The buttons above a toy stay in one line, and the Tools menu stays inside the window.

### Fixed

- **The Agent goes on after a full drive.** When the drive filled up in the middle of a job, the Agent stopped for good and the job said "working" until Curlicue was opened again. Now it says that the drive is full, waits, and goes on after Resume.
- **Two sizes of the same Strata model can both be opened.** Before, only the first one worked. And when Strata refuses a model, Curlicue says why, and no longer blames the memory.
- **The Agent is not sent after a fault that is not there.** When Windows was short of memory, the browser that tries out its pages could close, and the model was told to look for an endless loop in code that was right. Now there is a second try with a new browser first. If there is no memory left at all, the job pauses and can go on later.
- **A picture, a song or a chat can be deleted while it is being read,** for example by a virus scanner.
- **Nothing is missing for a moment.** When Curlicue read one of its lists just while it was being saved, the list could count as empty: a folder was gone from the list, for example. Now it waits for that moment.
- **A model whose file is gone** is no longer shown as ready.
- **When something in Curlicue itself breaks in the middle of an answer or a picture, it says so.** Before, the work sometimes just ended without a word.

## 1.53.16

### Fixed

- **Curlicue counts the memory that Windows can still give correctly.** The page file often grows by itself when it is needed, and that room was left out. So a message could name too little.
- **A damaged file no longer keeps Curlicue from opening.** After a power cut a file can be empty or full of rubbish. All small files that Curlicue keeps were broken in 13 ways: three of them stopped the start. Now it opens every time.
- **One damaged chat or folder no longer hides all the others.**
- **Saving waits for a moment when another program, such as a virus scanner, is reading the same file.** Before, a chat or a planned task could fail to save.
- **A full drive no longer loses an answer.** When the drive filled up while a model was writing, the window said "working" for ever and the answer was gone. Now Curlicue says that it is not saved yet, keeps it, and saves it by itself as soon as there is room.
- **Messages that wait in the line always get their turn,** also when the one before them could not begin.

## 1.53.15

### Fixed

- **"Bad allocation" now says what it means.** When Windows gives a model no more memory in the middle of an answer, Curlicue tells you so and what helps. It also closes the model, so that the next try begins with that memory free.
- **Models keep less when memory is tight.** Beside a long conversation, a model keeps copies of what it has read. With little left for Windows to give, it now keeps 4 and not 32.

## 1.53.14

### Fixed

- **Computer no longer says that it did something when it did nothing.** An answer such as "I have skipped the ad" without a single click goes back to the model, which has to do it or say that it did not. If it claims it again, Curlicue tells you that nothing was touched.
- **Computer sees better whether a click worked.** It also compares how the window looks before and after, and it can press a button by its name.
- **In a live talk you get the word.** Speaking over an answer stops it also when it is loud, and nothing new is said until you are done. You have more time to finish a sentence, and one that stops in its middle waits for the rest.
- **You can allow things by speaking, commands too.** In a live talk, Computer reads its question to you, with the command if it is short. Say "yes", "no", or "yes, always" for this chat. "Yes, but…" is not taken as a yes.
- **The first call sets itself up.** What is missing is fetched one thing after the other, and then the call begins. Before, it told you to press a microphone that was not there. Computer has a microphone button now too.
- **Four voices to choose from, and no more:** two men and two women. Press one to hear it.
- **"Can you end the call?" ends the call.**
- **A model that will not run now tells you the real reason.** Windows promises memory to programs, and never more than your RAM and the page file together. When that was used up, Curlicue blamed the graphics card, although it was not full. Now it says what is missing, how to change it, and which of your models fits.
- **When the graphics card runs full in the middle of an answer, Curlicue says so,** and no longer shows a number of Windows.
- **On your phone, answers are whole again after a gap in the signal.** An answer that ended while the phone was out of reach stayed half written there.
- **A message from your phone is never sent twice.** When only the reply of your PC got lost, sending the same words again made a second message.

## 1.53.13

### Fixed

- **Clicking Curlicue twice opens it once.** The second click waited 40 seconds and then said that a port is in use. Now it brings up the window.
- **A power cut cannot lock you out.** If the file with your settings and Agent jobs is damaged, Curlicue opens all the same, takes over what can still be read, and keeps the old file. Chats are not in that file.
- **A full drive is called a full drive.** At the start, Curlicue blamed a port, or did not open and said nothing.

## 1.53.12

### Fixed

- **Downloads work again where Windows holds an outdated certificate.** On such a computer, nothing from GitHub could be fetched: no update, no program for the models. The connection is checked as strictly as before.
- **The Agent can test games in which you hold a key.** In a test, a key was let go in the same instant as it was pressed, so a game that moves while a key is down never noticed it, and right code was called wrong. One job lost 24 minutes to this.

## 1.53.11

### Fixed

- **The Agent mends a fault that its own repair brought.** A repair could make a page wider than a phone, and the job then ended with only a warning. What the program itself measures now gets one more try.
- **When Windows will not start a model at all,** because the memory is full or a virus scanner took its program away, Curlicue now says so and what to do. Before, it showed a line of Windows code.
- **Messages about pictures and videos say "picture" and "video" again.** When memory ran out, they showed an inner name with numbers.
- **A full drive no longer makes a finished picture look like a failed one.**
- **On the Wi-Fi of a hotel or a train,** where a sign-in page answers in place of everything else, Curlicue now says that you have to sign in first. Before, it showed an error that only a programmer understands, and a map could keep that page as one of its pieces.

## 1.53.10

The first minutes, seen with the eyes of somebody new.

### Better

- **Download is enough.** The first model you get brings the program that runs it along. Before, that was a second button, and the page warned about it twice.
- **The program comes by itself when the connection is back.** A model already did that, and the program that runs it did not.
- **The Agent says so when a step breaks an earlier one.** It was told that all tests pass, and then refused again and again.
- **In games, a shot does not hurt the one who fired it,** unless you ask for that. One game ended with the first shot.
- **The Agent mends tests that trip over each other.** When a test only fails because an earlier one left something on the page, it now gets a fresh page by itself. One job lost half an hour to this.
- **Some models thought without end and then said nothing.** In the Agent, such a thought is now ended in time, and the answer comes.

### Fixed

- **Computer mode** started the part that works on your screen after every question, also when it was not needed.
- **A mistake inside Curlicue is told in plain words** and no longer leaves a page waiting for an answer.
- **Downloads that were broken off** leave no half files behind that nothing needs any more.
- **Your settings and lists are saved safely.** If the computer goes off in that moment, the old version is still there.

## 1.53.9

Models whose work got lost on the way, and entries that can be deleted.

### Better

- **Commands that the model server dropped now arrive.** One family of models wrote its commands whole, and the Agent saw nothing of them, so every try failed. Curlicue notices it by itself and reads what the model really wrote.
- **The score of a game moves while you play.** One stood still on the page until the game was over.
- **Too little memory is no longer blamed on the page.** When Windows had given away all its memory, a sound page counted as frozen. Now the job waits and says why.
- **What can be added can be deleted.** A board came out on which nothing could ever be removed. Boards, lists and trackers are now planned with it, and their cards can be taken by their words.

## 1.53.8

The Agent tries what people do with a mouse and a phone.

### Better

- **Cards that cannot be dragged by their words are found.** On one board the words swallowed the mouse, and only a thin edge moved the card. Now a real mouse tries it, without asking a model.
- **A page for a phone is looked at on a phone.** If your wish says so, the model that judges the look gets a picture at that width.
- **Better advice when things are too wide for their row,** and a more exact measure of how much of a button is covered.
- **You are told when nobody looked at a page,** because none of the job's models can see pictures.

## 1.53.7

The Agent looks at two things side by side.

### Better

- **Sync shows how full it is** in the corner of its window, such as 2.4 / 10 MB.
- **The window that brings in chats from elsewhere** names one more service and says where to find the export.
- **A board or a list is filled with two entries before the look.** Some faults only show when there is a second column beside the first one.

## 1.53.6

Pages for fingers, and small web servers.

### Better

- **A tap that never arrives is found.** Twice, a tap on one card's bin deleted the next card, and the Agent called it finished. Now every page is tried with a finger, without asking a model.
- **Two more faults of a page are measured:** a button that lies on other words, and colours that are used but defined nowhere.
- **Servers that the Agent makes are tested with real requests.** One passed all its tests and answered nobody, until a review noticed.
- **Their page is a file of its own,** so the Agent can look at it, and what people enter is still there after a restart.

## 1.53.5

The Agent checks whether a repair really repaired something.

### Better

- **What a review found is tried out again after the repair.** If the fault is still there, the Agent goes back to it, even if all tests pass.
- **A planner that cannot see pictures no longer stops the job.** The page is then measured and used, but not looked at, and the Agent says so.
- **The look at a page is more reliable.** In 10 trials with a page that was all grey, the Agent never again took the question for words on the page. Before, it did so every time.
- **Fingers are tested like fingers.** The Agent's tests can tap and drag as on a phone. Before, a tap on one card's bin could delete the next card, and no test noticed.
- **What sticks out of its box is measured,** such as a button that covers the next column.
- **A message that only appears later,** such as "Paused", is no longer called missing.

## 1.53.4

The Agent knows when one test got in the way of another.

### Better

- **A failing test of a page is tried once more by itself.** If it passes alone, the Agent hears that something from an earlier test was still there, and no longer searches for a fault in code that may be right.

## 1.53.3

The Agent sees what a program prints.

### Better

- **What a program prints during a failing test is shown to whoever repairs it.** One job searched for 41 minutes for a cause that the program had printed all along.
- **Tests can no longer harm the project.** If a test changes or deletes a file of the program, the file is put back.
- **The second coder is asked sooner,** as soon as the first one has gone round in circles once.
- **Plans hold results and no thoughts.** A statement in which the model still doubts its own sum no longer gets into a plan, and a plan with a time limit is asked what happens to somebody who is done early.
- **Servers** are tested on a free port and stopped again, and they listen on this computer only, unless you want others in.

## 1.53.2

Dragging is tested as you do it.

### Better

- **The Agent tests dragging with real events.** A board passed its tests although no card could be moved: the test had only called a function.
- **Your words win in one more place.** Who asked for 10, 15 or 20 percent could get "any percentage", because the Agent had answered a question of its own that way.
- **A song and a 3D model that are ready in the same second** both show up at once.
- **A script that replaces its own function by accident is noticed.**
- **When the Agent uses a page like a visitor, it no longer deletes what it has just made,** and it can send a form that only knows the Enter key.

## 1.53.1

The Agent finds faults on a page sooner.

### Better

- **Whoever repairs a page hears where the fault is.** The Agent saw a number without a word and knew its place, but did not pass it on, so nothing was mended.
- **A review can no longer send the Agent after nothing.** A point that says itself that the code is right, or that only calls something unused, is left out.
- **Corrections of a plan arrive.** When the check of a plan finds a wrong sum, the right one now stands in the step itself. Before, the wrong one stayed beside it, and tests and reviews stumbled over it.
- **The same slip in several tests is corrected at once,** and not one test after the other.
- **The Agent no longer mistakes its own question for words on the page** when it looks at a picture of it.
- **A review asks about the end:** what somebody sees who does everything right. A quiz with nine right answers used to end in "Game over". For quizzes and mazes the plan also gets a few rules, such as walking the way that one looks.

## 1.53.0

Record a whole meeting with the microphone.

### New

- **Talk for as long as you like.** Press the microphone in Chat. Up to four minutes, your words go into the box as before. Keep going, and it becomes a recording that is written down on this PC with the time of each part, for two hours at most. If you go to another section, it ends, and what was said is kept until you come back. You can also save the sound.
- **Use the models that you have already.** Curlicue finds models that LM Studio, Ollama or the tools of Hugging Face have downloaded, and offers them at the first start and under Models. It uses them where they are: nothing is copied, changed or deleted. Some of Ollama's models only work in Ollama, so those are left out.
- **Two models on the same question.** Press the two columns under an answer and choose another model. When it is done, both answers stand side by side, and you choose which one goes on in the chat.
- **Diagrams are drawn.** Ask for a flowchart, or for who sends what to whom, and you see the picture and not only its code. This works with the common kinds of Mermaid, the language that most models use for it, and nothing is fetched from the internet.
- **Ask about a passage.** Mark some words in an answer and press "Ask about this".
- **A new toy: Sleeping hedgehogs.** Brush the autumn leaves away and wake nobody. The numbers say how many sleep right beside a square. Three sizes, and no garden needs a guess.

### Better

- **The Agent tries out a finished window program.** It starts a copy where you do not see it, fills in the fields, presses every button and mends the errors. Before, all tests could pass while the first button did nothing. For programs made with tkinter, the windows that come with Python.
- **The Agent notices an empty game.** When it looks at a picture of the game, a field with nobody to play against is now a fault.
- **The Agent measures whether something lies over a button.** A chart that covered half a button, so that clicks did nothing, went unnoticed before. It checks at the size of a phone too. It also notices a drawing that stays empty after the first entry, and letters in the same colour as what is behind them. An empty board or list gets a few entries before it is judged.
- **Less going in circles with small models.** Small slips at the beginning of a file are mended when it is saved, and page tests understand two more ways of writing that small models like. When a model invents a function, the error names those that exist.
- **A pop-up box no longer counts as a frozen page.** When the first button of a page opened one, the Agent believed that the page had stopped, and went on repairing a page that was right.
- **Renamed files keep their ending.** And the Agent no longer asks about an idea that it has just turned down because it went against your words.

## 1.52.0

Long recordings, written down on your own PC.

### New

- **Recordings of up to two hours.** Drop a meeting, a lecture or a voice memo into Chat. It is written down on this PC, with the time of each part, and you see how far it is. Then ask for a summary, the decisions, or when something was said. Before, twenty minutes was the most, and without times. English only for now.
- **See what the model reads.** Click a file in a chat: the text of a PDF, or what was said in a recording. Copy it or save it as text.

### Better

- **The Agent lets every game run on for a minute.** Until now only games made with its own kit. The clock is turned forward, so it takes a few seconds, and faults that come late are found.
- **Games that are far too slow are noticed.** If enemies need minutes to cross the field, the Agent says so and mends it. It also clicks on the field now, as you would.
- **The Agent does not argue about the same thing twice.** When a reviewer wants something that a test rightly forbids, the decision is now remembered. In one real job this cost six minutes.
- **Toys:** the flock turns before the edge instead of squeezing against it, and the lava lamp glows softly.

## 1.51.0

The Agent plays your game before it says finished, and sticks to what you asked for.

### New

- **Read the page.** Put a link in your message, and a button offers to open that one page for the model. You do not need to switch Search on, and no search service is asked. Without it, the model is told that it did not see the page, so it does not make one up.

### Better

- **Web pages of the Agent look finished.** Every new page starts from a ready stylesheet with five themes: a proper top, cards, tables, forms and buttons. It works offline, like everything the Agent makes.
- **The Agent uses a page before it judges it.** It fills in the fields like a visitor and presses the button a few times, so an empty list or a chart without names no longer passes. It also checks that a website fits a phone.
- **The Agent mends small faults too.** When it looks at a page, calls it fine and still names a fault, that fault is checked and mended once instead of being lost.
- **The Agent plays your game before it says finished.** A minute of game time, once without touching anything and once shooting and moving. It notices when nothing happens any more, when one touch costs every life, when the game stops with an error, and when the score stands there twice. For games made with Curlicue's own game kit.
- **The Agent does what you asked, not what is easier.** What it decides without asking is now held against your words. "By the date they were taken" stays that, and does not turn into the date of the file. It also knows how to read that date from photos, iPhone photos included.
- **The phone page on small iPhones.** Menus no longer make the iPhone zoom in, and the buttons under Tetris fit the smallest screen.
- **Other:** a result that was ready very quickly stayed closed on the shelf. Now it opens by itself.

## 1.50.0

Music, 3D models, an AI that can use your screen while you talk with it, and a folder you can ask.

### New

- **Other**, a new section. **Music:** describe a song, write the words if you want it sung, and a model on your PC plays it. **3D model:** give it a picture of a thing, turn the result round in the window, and save it as a GLB file for games and 3D programs. Each needs a program and a model of its own, 5 to 6 GB, fetched when you press Get it. Both need a good PC and take minutes.
- **Use my screen**, a switch under Agent > Computer. The model sees your windows, and clicks, types and scrolls for you. Move the mouse yourself and it waits. A line at the top of the screen says what it does, with a Stop button. It asks each time before it sends, buys, deletes or installs, and it cannot type in password fields. Models make mistakes, so stay near. If you say no to something, the app itself tells you that it was not done.
- **Call it.** Talk with it while it works on your screen, and change your mind in the middle. It listens and answers on your PC. English only for now.
- **Your models in other programs.** Editors, notes apps and your own scripts can use the models of Curlicue through an address and a key. Only on this PC, and off until you switch it on: Settings, in Advanced.
- **Ask a folder.** The folder button in the message box: choose a folder on this PC, and ask about everything in it, such as contracts, notes, papers or manuals. Each answer shows which files it comes from, and a click shows the file in its folder. PDF, Word, Excel, PowerPoint, mails, web pages, text and code can be read, pictures and scans cannot. Nothing goes online, your documents are not changed, and when a file changes it is read again by itself
- **Topics in Chat.** Keep chats together that belong together, and give them instructions of their own, such as "I rent a flat, answer in plain words". A topic can have a folder too, and every new chat in it asks that folder.
- **Every answer stays.** "Answer again" used to throw the old answer away. Now you can go back and forth between them with the two arrows under the answer, also between those of different models. The one you see is the one that counts for the rest of the chat
- **Saved prompts.** Type / in an empty message box to use what you ask often. Write {something} in a prompt where you want to fill in a word each time. The star under one of your messages saves it
- **A new toy, Loop:** light squares on a grid and make a beat that goes round and round

### Better

- **A full disk no longer means a weaker model without a word.** The setup says which better one your computer could run, and how much to free for it.
- **If the suggested model is on your disk already**, one button uses it, and nothing is downloaded twice.
- **A model that suddenly crawls:** when other programs fill the graphics card, the small helper that makes a model fast can make it slow. Curlicue notices, and goes on without the helper.
- **Long chats forget less.** When the beginning no longer fits, or a full chat went on in a new one, Curlicue looks up the earlier parts that fit your question and shows them to the model. If it still cannot see something, it is told to say so and not to guess.
- **Tables are added up exactly.** Small models add badly. So Curlicue works out the totals, averages and sums by month or kind in CSV and Excel files itself, and the model reads them off. Meter readings are not added up: it gives what was used between the dates.
- **The Agent remembers its own complaints.** When it looks at a page again, it checks whether each thing that it found wrong before is really gone
- **Forms by the Agent:** when the browser itself stops a form, the Agent is told so. And a second model has a go as soon as the same failure comes back, not only at the fourth try.
- **Games by the Agent** say how to start, count the first key as a move, and turn at once
- **Music on a card that is too full:** the processor makes the song then. Before, it stopped after a few seconds with too little memory

## 1.49.0

Two portals to play with, a fractal without an end, and opponents at the pool table who can play.

### New

- **Two portals**, a small game under Toys: bring the ball into the ring. Click a light wall for the blue portal, right click for the orange one. What falls in fast comes out fast. Eight rooms, with a cube, a button and a pool to keep out of.
- **Three opponents at the pool table:** the Hedgehog is easy, the Fox is in the middle, and the Owl is hard. Before a shot they think it through, so they no longer hit nothing. Click the name to play against another one.

### Better

- **The endless fractal really has no end now.** It dives on and on without a jump, sharp at every size, and the graphics chip draws it. Click for another place, hold to dive faster, hold the right button to go back out.

## 1.48.1

Video models show up after the download, and the microphone in Image works straight away.

### Better

- **The microphone is not offered twice.** In Image it asked for the download again although it was there already. Now it listens straight away.
- **It stands above "Draw it"**, so the row with the sizes has room, and the red light round it is in the middle.
- The window that offers the microphone or the voice is easier to read.
- **Video models that came without their other files** can be finished: Models shows them, with one button. Before, one that was looked for by its name under "To talk to" was fetched alone, and never showed up under Video.
- Searching for videos or pictures also finds models whose maker did not say what they are for, and the fast small video model gets the right settings.
- The balls in the peg shooter fall faster.

## 1.48.0

Bring your old chats along, and a clean way out if you ever want one.

### New

- **Your chats from elsewhere.** Under Settings, "Chats from elsewhere" reads the file that ChatGPT, Open WebUI and some others give you with everything you wrote there. The chats stand under their old dates, and you can go on with any of them. All of it happens on your PC, and they stay there until you choose to sync some. Pictures don't come along.
- **Uninstall, in the settings.** Tick what else should go: models, projects, images, chats, and the engines. It shows how big each one is and where it lies, and asks once more before anything is deleted.

### Better

- **The endless fractal is sharp.** It is counted as finely as your screen can show, and twice as finely when it stands still.
- **Long lists of chats open quickly.** The newest 200 are shown, with a button for more.

## 1.47.0

Nothing has to wait for you any more: what you ask for while something runs, stands in line.

### New

- **A line for pictures, videos and jobs.** While something runs, Enter puts the next one in line, in Image and in Agent. Stop stays where it was. What waits is on the left, with a cross to take it out and Undo to put it back. Jobs of the Agent are still in line after you close Curlicue.
- **Talk instead of typing in Image.** The microphone is there for pictures and videos too.
- **Videos on your phone.** With a video model on your PC you can make them from the phone, begin one with a photo, watch them there and save them. Pictures and videos can wait in line from the phone as well.

### Better

- **Private mode lets everything else finish.** What was running when you went in is not cut off. A private question waits until it is done.
- **The end of a video is no "1 s left" any more.** After the last step the video is still put together, and that can take minutes. Curlicue now says so, measures it, and tells you how long it takes from the second time on.
- **The phone keeps what you are typing** when the PC starts something else.

## 1.46.0

Python environments work again, and a job can change its models while it runs.

### New

- **Change the models of a job while it runs.** They are in the column on the right. The new one takes over after the reply that is being written, in the middle of a step too, and only for this job.
- **What is new goes all the way back.** Scroll down for every version since the first one.

### Fixed

- **Make an environment** said "No module named pip" on every computer that was set up with the installer. Curlicue now mends its Python by itself, without the internet.
- **After a download of Python packages** the environment can be made right away, without closing the box.

## 1.45.0

### New

- **Run and Stop for the Agent.** A button in the corner runs what was made: a page right there in the window, or a Python program with its output and a line to type in. The Agent names the file to run, and you can choose another. Pages have no internet and programs run in the sandbox.
- **Acorn clicker**, a new toy. Click, hire squirrels, build barns, and come back later: it goes on for up to 8 hours while Curlicue is closed.
- **Solitaire can be played.** Click it for a deal that can be won. Pull the cards or click them, with Undo and Hint.

### Better

- **Find my best model no longer hangs** at "Looking at your computer" in Simple. That happened to everybody who had Curlicue before the choice between Simple and Advanced.
- **Toys that only speed up do it with the right button**, so a click no longer does two things. On a phone you hold as before.
- **Simple asks less**: the technical choice about helpers is under "More options".

## 1.44.0

### Better

- **Video makes videos again.** After switching from Draw or Edit, the picture model could stay chosen, and you got a picture.
- **Image shows how long your words may be**: 2,000 characters. Before, a longer text only got "Write a few words first".
- **Improve the words takes a long text too**, up to 12,000 characters, and a model makes it short enough to draw.
- **The model search finds many more models.** Under Chat it left out every model that can also see pictures, and today that is most of them.
- **Strata is offered only for models that it can run.** Before, it was offered for any model too big for the graphics card.
- **Short messages appear at the top** and no longer cover the message box.

## 1.42.0

### New

- **You say which model is for what.** Every model under Models has Chat, Code and Speed buttons. Your choice goes before what the test found, and can be undone.
- **Your models in the order you like**: by speed, or by parameters.
- **Look for another no longer loses the result.** It is put aside, and Back to the last result brings it back, even after a restart.
- **Get a model** at the top of Models takes you straight to the suggestions. Those you do not have yet come first.

### Better

- **The model menu in Chat is shorter**: the speed and the size, and nothing else.
- **Letting in an iPhone works again.** The preview of its camera counted as a second phone. Now several can wait at once, each with its own number, and up to 20 can stay in. Each gets a key that no other phone can read.
- **Zoom in the agent's plan**: turn the wheel to zoom in on a step, and pull the plan to move it.
- **The agent uses the models you chose, and no others.** A model that you give Code under Models now writes the agent's code too, and one that you give Chat plans for it. Before, an older model could still step in.
- **Models in Chat make up less.** They are told to say "I don't know" instead of inventing a name or a date. In our test with a small model, confident wrong answers fell from 12 to 3 of 41. They still happen: check what matters.
- **The numbers behind a searched answer, such as 1 or 2, are now links** to the page that it came from.
- **Pages open even when a model writes the block a little wrong**, such as right behind a sentence.
- **No pointless searches** when you only want something made up.
- **Good answers go before speed in the suggestions.** With 12 GB on the graphics card or more, the quick model is now one that also answers well, and no longer the smallest.
- **Better help with code on smaller cards.** Cards with 6 to 12 GB get a much better model for code. A part of it runs in the computer's memory: slower than others, but still quick to read.

## 1.41.0

### New

- **Curlicue can read to you, on every PC.** If no voice is installed yet, pressing the speaker in Chat offers the download: 150 MB, once. The voice is made on your PC, and nothing of it is saved or sent.

## 1.40.0

### New

- **Your best models on top.** After "Find my best model", the model menu in Chat starts with what won here: one for Chat, one for Speed, and one for Code if you asked for code. The others stand below.
- **Tokens per second on the result.** Each winner shows its speed with the settings Curlicue found, and without any.
- **More memory for models.** Some laptops let you give the graphics chip a bigger part of the memory. Curlicue sees when yours can, and shows how, step by step with pictures. Or press "I don't mind, just let me try the models".
- **Every model we tested**, in Advanced under Models. The suggestions are better too: they follow how the models did in our tests, and not only their size.

### Better

- Finding fast settings never ends slower than with no settings at all. Models that always think first were measured wrongly, and are measured again the next time you look for your best model.
- A speed now counts new text, thinking and changed text together, as in everyday use.
- Curlicue reads from Windows how much memory the graphics chip may really use. On some laptops bigger models are suggested now.

## 1.39.0

### New

- **The microphone is always there.** If your PC cannot understand speech yet, pressing it offers the download: 200 MB, once. Your voice never leaves the PC.
- **A word about Search.** The first time you switch it on, Curlicue says that a search service sees the search words.

### Better

- The squirrel in the logo and the icon was drawn again. It has an ear, an eye and a nut at last.

## 1.38.0

A start that nobody can get wrong, and the right program for your graphics card.

### New

- **Simple or Advanced.** Curlicue asks this once, at the very first start, with two cards. Simple then needs one press: it suggests a model, gets it, tries it out and makes it faster. Advanced keeps everything else.
- **Pause and Go on.** The setup can be paused at any time. It also goes on where it was after you closed Curlicue or lost the connection.
- **It says what to do meanwhile.** You see about how long everything takes, when you can use the computer, and when it is better left alone.
- **The version for your graphics card.** Find my best model can fetch the llama.cpp made for NVIDIA, AMD or Intel cards, and compare it with the usual one. It stays only if it is faster. This is a checkbox that starts off.

### Better

- If the program that runs models is missing, Curlicue gets it by itself. You no longer need to run the installer again.
- The installer no longer stops when that download fails.
- Go on also works when a download is not in the list any more.
- An update in the middle of a comparison no longer throws it away.
- In Simple, results can be copied from their folded table.

## 1.37.0

### New

- **How long a model takes to open.** Curlicue remembers it on your computer, leaves out the odd ones, and counts down the next time.
- **Send a report.** When something breaks, Curlicue offers one. You read it, change it, and press Send. Nothing is sent by itself.
- **The Copilot key** can open Curlicue, if your keyboard has one. Settings has a switch for it. Windows asks for permission, and it works after a restart.

### Changed

- **Nothing is tested twice for nothing.** What a model knows and how well it codes is tested again only if the questions, its file or settings that change its answers are new. A new predictor only brings new timing.
- **Models stay open** from one test to the next, instead of being opened again each time.
- **Find my best model** keeps the computer awake while it works, unless it runs on its battery. It says about how long it still takes, and the steps of all models stand in line.
- **Strata** gets the same timed work as every other model, next to plain llama.cpp.
- **Image in Simple** asks only what you want to see and its shape. Size and number are behind More, and models are named only when there is a choice.

## 1.36.0

Big models with a lookup table are fetched whole, and judged by what your graphics card really has to hold.

### New

- **Lookup tables**: some models keep a big table in a folder of its own. It now comes along with the model, and a second size of the same model uses the same one.

### Changed

- **Get a model** no longer calls a model too big because of a table that is read from your disk.
- **Models in Simple** is in plain words: no names of graphics cards, no folders, no memory sizes.
- **Making a model faster** chooses a longer memory for it only if it still found what was said early in a long chat.

## 1.35.0

Simple is simpler, and Advanced is called Advanced.

### Changed

- **Simple** and **Advanced**: a choice of two in the corner, where a switch was before.
- **How fast each model is** stands in the model menu of Chat and under Models: optimised, and not optimised as soon as that was measured. Tune a model again to measure it.
- **Models opens at once** with the list of the last time, and checks your files behind it.
- **Settings in Simple** show five things. The rest is there under More.

### Fixed

- **Presses inside Settings and other sheets** could do nothing: on links, on parts that fold open, and on switches.

## 1.34.0

Curlicue now shows what its settings are worth.

### New

- **Against no settings at all**: tuning a model, and **Find my best model**, also run it once in plain llama.cpp with nothing set, and then tell you how many times as fast it is now: all together, and for writing, reading, editing and thinking. A model that was tuned by an older version gets this run the next time you tune it or look for the best model. The plain run keeps the length of conversation that the model had before, so the comparison is fair.

- **Simple view**: each model says how much of a chat it remembers, in pages.

### Changed

- **Phone**: the small server now counts how many phones are linked and used each day. These are two numbers, without a word about which phones. The app itself still reports nothing.

## 1.33.0

Curlicue finds better settings for your models, and tells more exactly which ones fit.

### New

- **Models that are bigger than your graphics card** can be much faster: tuning now tries to leave more of the card free and to read in bigger pieces. On the PC where this was measured, seven of them wrote 1.3 to 2.2 times as fast with more room. That works for models that use only a part of themselves for each word. For others Curlicue now says that a smaller size is the better choice, and does not spend an hour on them.
- **A second chance for predictors**: if guessing ahead makes a model slower, because the card is full, it is tried once more with smaller pieces.
- **Shared with memory**: the list of sizes says which ones are too big for the card and still good to use.
- A new small and very quick model among the suggestions.

### Better

- **Does it fit?** now counts what Windows and your open programs keep of the card.
- Settings that are quick in a short test and slow in a long conversation are not kept any more.
- **Find my best model** also looks at how quickly a model reads, not only at how quickly it writes.
- Models that always think get more room in the tests, and the official tests ask them in the way they are made for. Some of their scores were too low. If you start such a test again, it begins from the first question.

### Fixed

- Programs that draw over games could make a model crash while it was loading.
- A model that always thinks could be marked as giving wrong answers, because it was cut off in the middle of a thought.

If you tuned a model before, tune it again to get the new settings.

## 1.32.0

Strata, the second engine, can be installed with one button.

### New

- **Install Strata** under Models in the full view. Curlicue says how much it downloads before it starts, checks the file, and can update or remove it again. Nothing comes with Curlicue itself, and a Strata that you installed on your own is left alone.
- **Find my best model** can try Strata too, if you tick it. It is offered for models that are too big for the graphics card, and for those only. Speed and answers are compared with the same questions as always.

## 1.31.0

Your phone is better protected, and the toys fit its screen.

### New

- **Let it in**: a new phone waits until you press a button on your PC. The code works only while its page is open, and after that it is good for nothing, also for somebody who took a photo of it.
- **A PIN for the phone**, if you want one: press the button with the sliders on the phone. Your PC asks for it when the page opens. Face ID or a fingerprint can open it too. After ten wrong PINs the phone is taken out.
- **Oval room**, a new toy: a wave of balls from one marked point meets in the other one, whichever way each ball went. From any other place it gets lost.
- **Strata, a second engine** (a trial, for those who like to measure): if you have Strata on your PC, a model can run with it too, and you can compare the two. See Models, Details, and the setup guide.

### Better

- **Phones that are in already** go on as before. To give yours the new protection, remove it once under Settings, Phone, and let it in again.
- The keys of your phones are locked with your Windows account now.

### Fixed

- Toys that were cut off at the sides of an upright phone are seen whole. In Bird school, Driving school and Colour borders the network stands below the game, big enough to read.
- On curlicue.dev, a second press on the slider soon after the first one was lost.
- The phone said "Connecting" although your PC was there, until you pressed New chat.

## 1.30.0

Your phone has the tools, search and the toys now.

### New

- **Tools on the phone** (Phone is still a trial, off until you switch it on under Settings): recipes, quizzes and flash cards, charts, live sums, checklists, maps, web pages and Run Python work there as in Chat on your PC. Press the button with the sliders beside the paper clip.
- **Search on the phone**: your PC looks things up, and the answer shows where. As on the PC, it is off again in the next chat.
- **Cooking on the phone**: one step at a time, with big buttons. If you allow messages, your phone also tells you that a timer is over while its screen is off.
- **Toys on the phone**: all of them, also while your PC is off. Games that need keys or a right click on the PC have buttons. If you do not want toys there, switch them off under the sliders at the top.

### Changed

- The sections on the phone are at the bottom now, where your thumb is.
- Charts are easier to read in a narrow window.

### Fixed

- "Start cooking" showed an empty page instead of the ingredients.

## 1.29.0

Pool against the fox, a squarer pinball table, and water you can shake.

### New

- Pool is a real game now: eight-ball against the fox. Point to aim, hold and pull back, let go to shoot. The fox gets better every time you win.
- Last leaf: pass a +2 on with a +2 or a +4 of your own, and the next one has to take them all.

### Changed

- Pinball has a new table that is nearly square, so everything on it is bigger on a small screen.
- Water: a right click shakes it, and the lines around it are gone.
- Tidy cupboard: two of a kind now differ in size, so each one fits only its own shadow.
- Slice: the words of the game have their own lettering, and the final score is cut in two.

## 1.28.0

Once you click a game, it is yours until you lose. Slice is a real game now. And the speed test helps models that are too big for your graphics card.

### New
- Slice: cut a shape and your game begins. You have three lives, and every shape that gets away costs one. So does a bomb. Now and then a whole bunch comes at once, and three or more in one go give extra points
- "Look for faster settings" now also handles models with experts that are too big for the graphics card. It tries how much of them the processor should take, and a cache for them on the card
- It also tries reading long texts in bigger pieces

### Changed
- The computer takes a game back only after you have lost, also when your mouse is somewhere else for a while: Tetris, Sand Tetris, Stack, Space visitors, Hungry hole, Merge, Brick smash, Chain reaction, Rope swinger and Car park
- In both kinds of Tetris the mouse stays with your board when it slides past the edge

## 1.27.0

Curlicue has a window of its own now. Before, it borrowed one from Edge.

### New
- The app is called Curlicue everywhere, also in the Task Manager. Parts named WebView2 run beneath it: that is the piece of Windows that draws the pages
- The window opens where you left it, in the same size
- The microphone starts when you click it, without a question that shows a number instead of a name
- If something goes wrong, the window says so in plain words
- Does the new window not start on your computer? Then Curlicue opens in the old one by itself

### Changed
- Your chats, pictures, models and settings stay. What the old window itself remembered starts afresh: high scores in the toys, the voice, running timers, and the model you used last

### Fixed
- Curlicue closes only its own window before an update, never another one with the same name

## 1.26.0

Finding the best model for writing code is a real contest now. If you compared your models before, compare them again: only the programs are new.

### New
- Sixteen programs instead of eight, and they get harder one by one. The last ones are the train connections of a day, a maze with keys and doors, figures with holes, planning work for several people, copying formulas in a spreadsheet, running a small language, counting the legal moves in chess, and finding types
- A model gets two tries at each program, and stops at the first that it cannot solve. So weak ones are done soon
- A program that is right at once counts twice as much as one that needs a second try
- Every try is kept, with what was wrong. You see them under Models, in the details of a model
- A model that is too big to run is marked, here and in the table of your computers
- With a private repository of your own for the sync, everything that the models write in the test can go along. You choose that before you start

### Fixed
- When models solved the same number of programs, chance decided which was best for code. A level goes to the faster one now
- Every model that can think does so on its first try. Before, some did and some did not, which was not fair
- A model that thinks although it was told not to gave only empty answers in the knowledge test, and got zero. It gets room to answer now
- A program that was cut off in the middle is not taken for a finished one any more
- Mahjong: now and then the last four tiles could not be taken away, however often you mixed them
- Plans of the Agent for programs that sort, rename or find files work with real files, not with pretend ones, and show what they will do before they do it

## 1.25.1

The Agent no longer looks for mistakes in code that is right.

### Fixed
- When a test opened a page again, buttons, keys and functions still belonged to the first copy of the page. Right programs failed for that, and the Agent spent up to half an hour on them
- A comment closed the wrong way made the rest of a script a comment. It is mended when the file is saved
- While a script has a slip and does not start, no test is thrown out for it. The message now says in which line the open comment or bracket begins

## 1.25.0

Ask about a document from your phone.

### New
- **Documents on the phone**: the paper clip there now takes PDFs, Word and Excel files and texts too, three at a time. A PDF is read on the phone itself, and only its words go to your PC, locked. Long ones are searched for what fits your question, as on the PC

## 1.24.1

Summaries of long documents in half the time.

### Better
- **Long documents**: a summary of about a hundred pages now takes under 4 minutes with a small model on a laptop. Before, it was not done after 8. While it reads, you see how much time is left
- After a summary, later questions about the same file are answered from it too, often within seconds

## 1.24.0

Ask about long documents, also with a small model.

### New
- **Long documents**: until now, the end of a long file was cut off when it did not fit into the model's memory. Now the app looks up the passages that fit your question, also when you ask in other words, and if they do not answer it, the model reads on. For a summary it reads the whole file part by part. In our test, a 4B model found one sentence in a hundred pages after 15 seconds on a laptop. All of this happens on your PC
- Under each answer stands how the file was read, for example "Looked up 13 of 262 passages in the file". So you know when something may be missing
- **Long texts that you paste** become a file you can ask about, and no longer fill the box

## 1.23.0

Small models answer in the right way more often, and money sums come out right.

### New
- **Interest, loans and savings**: ask what a loan costs each month, what your savings come to or what a car is worth in six years. The app now works these out itself, and you can change every number. Before, the model wrote the formula, and small ones often got it wrong
- **A recipe for more or fewer people**: give the amounts you have and say for how many you want it. The app does the sums, not the model

### Better
- **The right kind of answer**: with all tools on, a poem or a letter is text and a trip is a map. Before, small models often made a web page of them. In our test with a 4B model 54 of 54 questions got the right kind, before it was 45
- A chat that you start from another program is called after the text you brought, not after the button you pressed
- A place that a model names twice is on the map once

### Fixed
- **Phone**: a chat with a long title was wider than the screen, so that text was cut off on the right

## 1.22.1

Your PCs hear from each other at once.

### Better
- **Sync without an account is quick now**: what you write on one PC is on the other within seconds when both are on. Before, it could take five minutes. For this your PCs stay connected through our server, so it can see when they are on. What they say to each other is locked

## 1.22.0

Pictures travel between your PCs too, without an account.

### New
- **Pictures too**: with sync switched on, pictures now go straight from one of your PCs to the other while both are on, those in chats and those of the Image section. They are locked on your PC, and our server hands them on without keeping any. It is off until you switch it on, on both PCs: Settings, Sync, Pictures too. A picture that you delete on one PC stays on the other

## 1.21.1

One important repair for sync without an account.

### Repaired
- **Pictures in chats could get lost with the new sync** (since 1.19.0). It happened when two PCs already had the same chat, for example after moving over from a repository or after connecting anew, and the chat then changed on the other PC. Now each PC always keeps the pictures that it has. Please update both PCs before you switch the new sync on. Sync through a repository was not affected
- **Mahjong**: "Mix the rest" always helps now. About one of 25 big boards could end with tiles that nothing got rid of

## 1.21.0

There and back again, and a report when something does not work.

### New
- **Copy and go back**: when you asked from another program, one press copies the answer and brings you back to where you were. Then press Ctrl+V
- **Write a report**: when something does not work, Curlicue writes down what your PC is made of and what went wrong, for whoever helps you. You read it first and take out what you like. No chats are in it, and nothing is sent. It is in the settings, and beside each problem
- The tour shows how to ask from any program, with the switch for it

### Better
- **A game goes on when you make the window bigger**, or switch to the full screen. Before, it started anew
- The list of toys has more room while something is running
- "Make it friendlier" keeps what you wrote, and "Write a reply" answers as you, not as the sender

## 1.20.0

Help in every program, not only in Curlicue.

### New
- **Ask from any program**: mark text anywhere, hold Ctrl and press C twice, quickly. It opens in Curlicue, with one press for Explain it, Fix the writing, Make it shorter or Write a reply. It is off until you switch it on in the settings. A single copy is never read, and what you bring over becomes a chat like any other
- **Find my best model** can fetch a helper for models that you downloaded yourself, where one exists. A helper is a small file that makes a model faster. Curlicue then tunes the model again with it

### Fixed
- In Squirrel slingshot and Mini golf your very first pull was lost
- A recipe showed "1 cup | water" when a model wrote one line too many into it

## 1.19.0

The same chats on all your PCs, without an account.

### New
- **Sync without GitHub**: press Switch on under Settings, Sync, then type a code on your other PC. Your chats are locked before they leave your PC, up to 10 MB of text, and our server cannot read them. A repository of your own still works as before, and is the way to sync pictures
- **Delete it from the server** removes everything there at once. Your PCs keep their chats
- **Make room**: when sync is full, one press keeps the oldest chats on this PC only. A chat that is too long stays home, and does not stop the others
- **Check the download**: after each release, GitHub builds it again from the public source and compares every file. The results are on the project's page, under Actions

### Fixed
- Temporary folders of the test browser sometimes stayed in the data folder. They are removed now, old ones as well

## 1.18.0

Official tests for your models, and pictures from your phone.

### New
- **Official tests** under Models, Test: HumanEval for code and GSM8K for maths, with the questions that others use too. 50 questions give an estimate that says how sure it is, all of them give the real score. A test that you stop goes on where it was
- **What others measured**: under Details of a model, the scores that were published for it on Hugging Face, each with its source
- **Phone** (still a trial, off until you switch it on under Settings): send photos, make pictures and look at those you have, and see what your PC is busy with. A switch keeps the PC awake for it while it is plugged in
- **A code for each phone**: the code changes when a phone is in, and you can remove one phone without the others. Press the bell on the phone, and it tells you when an answer or a picture is ready (an iPhone allows that once the page is on the home screen)
- **Uninstall** from Windows Settings, Apps. Only the program goes: your chats, pictures and models stay, and it says where

### Fixed
- Blackjack and poker no longer call it your best when you have fewer chips than at the start

## 1.17.0

Fourteen new toys, and a first trial of chatting from your phone.

### New
- **Phone** (a trial, off until you switch it on under Settings): scan a code, and chat from your phone with the model on this PC. The messages are locked on the way, and only your phone and this PC have the key
- **At the table**: blackjack, poker against three animals, and Last leaf, where you match colours and numbers and get rid of your cards
- **Outdoors**: mini golf with nine holes, a squirrel slingshot against crows, and Guard the nuts, a small tower defence
- **To think about**: Curldle (guess the word), Curllion (the rarer your answer, the more it counts), mahjong, a cupboard to tidy, pins to pull in the right order, and shapes that fit together however you pull them
- **To look after**: a windowsill garden and a little acorn. Both live on while Curlicue is closed

### Better
- Games with words take letters only after a click on the word field

## 1.16.0

Three new toys, and a tag that shows which ones are new.

### New
- **Forest match**: swap acorns, leaves and mushrooms to get three in a row, 30 moves a round
- **Scissors paper rock** against the squirrel, which notices your habits
- **Endless fractal**: hold the mouse to dive in, and the right button to come back out
- Toys that came with the newest series of versions wear a "New" tag, and have a group of their own

## 1.15.0

Easier for somebody who has never used AI at home: one first step, plain words, and errors that say what helps.

### New
- Without a model, Chat shows the one step that comes first: **Find my model**
- When an answer or a picture fails, it says in plain words what happened, with buttons that help: "Try again" and "Choose another model". What the program itself said is folded away below

### Better
- The simple view has no technical words any more: how full a chat is stands there in percent, and speed in words a second
- Sync and connectors explain a problem in plain words

## 1.14.2

### Better
- **Find my best model** lists all your models. Those larger than the graphics memory were left out, though some of them are quick

## 1.14.1

### Fixed
- The lines under the memory bars in the corner lay over each other since 1.14.0

## 1.14.0

A fairer and harder comparison of your models, and you choose who does what for the Agent.

### New
- **Choose the models of the Agent**: under the request you pick who plans and checks, who writes the code and who helps when it is stuck. It counts for that job, or press "Always use these"
- **Python that asks**: a program with `input()` now waits for what you type, right under the code
- The installer shows where the app and the models go, and both can be changed

### Better
- **Find my best model** is much harder: 54 questions and 8 real programming tasks for each model, instead of 18 and 4. For chatting it takes the one that knows and solves the most, and speed only decides when two are nearly equal. For speed it takes the fastest one whose answers are still good, so a tiny model that answers nonsense at once does not win. Compare your models once more: earlier results are not used
- The result has a table with all models: knowledge, programming and speed
- "Send full answers to my sync" puts everything that the models answered in the test into your own private repository, so you can read it on another computer. It happens only when you press it
- Several questions become one quiz, and not a quiz for each question
- A connector's address works without `https://` in front, and a problem is said in the form, where what you typed stays

### Fixed
- On some computers Python added a line about its "real location". It is gone. It could also make right answers count as wrong in the programming tests
- The thoughts of a model no longer jump about while they are written
- Models mix up the tools less often with what they are asked to make
- The calculator shows names without underscores
- After an update the old copy could go on in the background and send old results. Now only the copy that started last sends anything to sync

## 1.13.2

Find my best model knows the models that you already have.

### Better
- A model that you got in another way, or in another size, is recognised and not offered again
- With more than one model you choose which are compared. Before, it took the four biggest
- Models that are set up to share the work with the computer's memory take part as well

## 1.13.1

A simple view for new people, and a result that you can copy.

### New
- **Simple view**: only Chat, Image, Toys and a short Models page. New people start with it. The switch in the corner brings Agent, tests and all settings. If you had Curlicue already, nothing changes until you switch
- "Copy result" under **Find my best model**: what it chose and how fast it got, as text
- **Your computers**, under Models: with sync on, each computer writes down its chip, its memory and how its models did in the tests. So you see which one is faster with a model, and whether a model should fit on the other one before you download it. It goes only into your own private repository. The sign of a computer is made up by chance, and models of private mode are left out

## 1.13.0

Curlicue finds the best model for your computer by itself.

### New
- **Find my best model**: say what you want it for, and Curlicue suggests the one model that suits your computer, with its size. One press gets it, tries it out and makes it as fast as it can be
- You can chat as soon as it is tried out. The slow part happens while you are away from the computer and it is plugged in, and stops when you are back. "Do it now" does not wait
- With several models it finds out which is best for chatting, for writing code and for quick answers, and shows how much faster they got here
- The first start asks one question instead of showing a list

### Better
- It goes on where it was after Curlicue was closed, and what you do yourself always goes first
- Dice: the ones you keep go to a shelf below the tray, in order from low to high

## 1.12.2

One restart now brings the newest version, also when several came out.

### Better
- "Update ready: restart" first looks whether an even newer version has come out, and puts that one in. All versions in between come with it
- "What is new" opens everything that changed since the version you had
- When the newest version does not start on your computer, the one before it that did is still put in

## 1.12.1

Problems with downloads are told in plain words, and the toys say in full how to play.

### Better
- When a download or a connection fails, Curlicue says what is wrong in plain words: no connection, a full drive, a file that another program uses, or a wrong date
- The line that says how to play a toy has a row of its own and is no longer cut off
- Acorn run shows a best score only once there is one

### Fixed
- Now and then a die came to rest leaning in the air

## 1.12.0

Downloads that stopped with a certificate error work, and your best scores in the toys are kept.

### New
- Twelve games keep your best score: pinball, peg shooter, acorn run, stack, both kinds of Tetris, chain reaction, merge, hungry hole, brick smash, rope swinger and space visitors. Only what you play yourself counts, never what a toy does alone. Private mode keeps none
- In most of them the first click now begins a game of your own, from the start, and nothing plays along until you leave it
- Space visitors can be lost: three ships, points for each visitor, and a blast every six seconds

### Better
- While nothing else runs, toys are drawn at the full resolution and as often as your screen can show, on every computer. When a model works, it gets the graphics chip first, unless Performance is on
- The Performance button says "144 fps"

### Fixed
- Installing the coding part, and other downloads, no longer stop with "certificate verify failed" on computers where Windows does not have all root certificates yet

## 1.11.0

Two new toys, a new look for pinball and the peg game, and all games by mouse alone.

### New
- Solitaire that plays itself, always wins, and ends with the bouncing cards
- Dice that really tumble, one to eight of them. Click a die to keep it for the next throw

### Better
- Pinball is an old wooden machine now, with printed art and drums that count. A click moves both flippers
- The peg game has five landscapes cut from paper, enamelled pegs and a basket
- The captain of the steamboat is our squirrel. He turns the wheel hand over hand, and the whistle sounds like steam
- No game needs the keyboard. In both Tetris toys a click turns the piece and the right button drops it. In Acorn run you hold the left button to run and jump with the right one. In the Toys section, W, A, S and D work for these too
- Laser room: only mirrors turn the beam, so a small move of the hand stays small

### Fixed
- The red car drives out of the car park. It used to jump to the exit

## 1.10.0

A coding agent for your own projects, built into Curlicue.

### New
- Agent > Code: choose a folder with code and say what to change, mend or build. A model looks through it, changes files and runs commands, step by step, and you see each change as it happens
- Every change to a file has an Undo button. It asks before each command, before it opens a web page, and before it reads a file that may hold passwords. It never writes outside of the folder
- A test with 12 small projects, from easy to hard, scores your models out of 100, so you can see which one is best at code. Press the name of the model under the text box
- A video or picture survives a graphics card that drops out ("device lost"). Curlicue makes it once more in small portions, and begins like that the next time. If that fails too, it says in plain words what helps

The engine behind it is opencode (opencode.ai), free software (MIT licence) that is not part of Curlicue: it is downloaded from its makers when you press Install (131 MB). It works with your own rights, outside the sandbox, so read a command before you allow it.

## 1.9.0

Seven new toys, and a performance mode for fast computers.

### New
- Chess against the computer, with three levels. Drag a piece or click it, and take moves back
- Pinball, with flippers on the arrow keys, targets, and several balls at once
- Acorn run: run, jump and collect acorns through the woods, with the arrow keys and space or with the mouse
- Peg shooter: aim, shoot, and clear the orange pegs
- Steamboat: an old film in black and white. Click to spin the wheel, and pull the cord for the whistle
- Laser room: turn the mirrors until the beam lights every crystal
- Corner logo: it bounces around, and now and then it hits the corner exactly

### Better
- Toys: “Performance” draws as many pictures a second as your screen shows, and sharper. It is on by itself with a graphics card of its own, and the button says how many pictures a second you get

## 1.8.0

A model that works on this computer for you, built into Curlicue.

### New
- Agent > Computer: say what should happen, and a model does it step by step: finding, reading, sorting and changing files, running commands, opening programs and pages, and searching the web. There is nothing to install, and no other window
- It asks before each command, and before it changes anything outside of its own folder, and shows what it wants to do first. Allow it once or for the whole chat, or say what it should do instead. Changes to files have an Undo button
- The test with 16 jobs is there too, and earlier scores still count. Press the name of the model under the text box

### Better
- This takes the place of OpenClaw, which was a program of its own with its own window. If it is still installed, the list of models has a button that removes it. Its files stay

## 1.7.0

Find picture and video models without leaving Curlicue, and play while you wait.

### New
- Models: search Hugging Face for picture models and video models too, next to the ones to talk to. Those that Curlicue can put together come first, and one press downloads the size that fits with all the other files it needs, then it is ready in Image
- What runs and what waits is shown at the side, in every section. Go to the toys while you wait: a message says when it is ready, and “Show” takes you there
- Videos have controls of their own: pause, a slider and the sound. A small player keeps one in sight while you go to other sections, with its name on it and not the address of this computer

### Better
- Models: the list from Hugging Face comes by itself when you open the section
- Image: “Improve the words” writes for models that draw in a few steps, which do not understand “no” or “without”. It keeps names, numbers and colours, says where things are, and leaves out signs and captions that nobody asked for
- Katamari: the ball jumps higher, and a click just before landing counts, so the jumps can be made

## 1.6.2

“Improve the words” works with real photos again, and the coin pusher is new.

### New
- The coin pusher is built anew: coins lie on each other and stay still until something pushes them, they fall and tumble over the lip, and the machine has depth. Hold the mouse to pour, and watch out for the green ones

### Fixed
- Image: improving the words for a photo said “The harness is not running”. Curlicue was running, but it refused photos over about 1 MB there
- When something cannot be sent, the message says so in plain words

## 1.6.1

The window behaves like an app of its own.

### Better
- F12 and the other keys of a browser do nothing any more, and the developer tools are switched off
- Right click offers “Copy” when something is selected. In text fields the usual menu stays, for pasting and spelling

## 1.6.0

A much harder test for OpenClaw models, news after each update, and pictures you can choose and bring back.

### New
- OpenClaw: the test now has 16 jobs from easy to hard, on a made-up computer where the result is checked. Each model gets a score of 100, and the best one stands first. Older results do not count any more, so test your models again
- Tasks: the list of models shows how well each one works with tools, and a new task starts with the best one
- Models: a list of the folders where models are kept. New ones can go to another folder or drive, the older folders are still looked at, and a model that you move to another of them is found again
- After an update, Curlicue tells you once what is new. You find it later under Settings
- Image: choose several pictures and delete them together. Deleted pictures can be brought back with Undo

### Fixed
- Image: a click on a picture shows it big again. That was broken in 1.5.2
- Sync: many pictures deleted at once stay deleted
- Models: a clear message with "Try again" when your models cannot be read
- Downloads: when Hugging Face has a problem (error 502 and the like), Curlicue keeps trying by itself and goes on from where it was, instead of giving up

## 1.5.2

Better words for changing a picture, gentler changes on the screen, and updates that show up by themselves again.

### New
- Image: "Improve the words" now looks at your picture when you change one, and at the part you painted. It uses a model that sees pictures
- What you delete shrinks away, and the toy makes room while the finished picture grows in
- Models: it shows when it is still checking your models, and reads them about three times as fast

### Fixed
- New versions are looked for every half hour and each time you open the window, not only every four hours. When a look does not work, it tries again after two minutes
- If Curlicue kept running for planned tasks, opening it again now starts the new version
- "Edit this" replaces the picture that was there before
- The OpenClaw and Tasks pages scroll

## 1.5.1

Several pictures at once keep their toy, and show how far all of them are.

### New
- Image: with 2 or 4 pictures at once, the toy keeps going from one to the next
- Image: a second bar shows the progress of all pictures together, and about how long is left

### Fixed
- Long model names no longer push the memory bars past the edge of the sidebar

## 1.5.0

Tasks that run at a set time, a test that finds the best model for OpenClaw, longer memory in Chat, and better words for pictures.

### New
- Agent > Tasks: plan what a model does each day, each month, every few hours or once. It can search, read web pages in a hidden browser, fill in forms, keep files and use your connectors, each only if you allow it. A notification tells you what came of it
- Tasks can go on after you close the window (a switch, off at first)
- Agent > OpenClaw: a test shows which of your models suits it, how fast it is, and whether it sees pictures
- Chat: choose how much a model remembers, beside its name
- Models: a test of how much a model can remember on your computer. Set it up does it too, and picks a longer memory when it fits
- Image: Improve the words lets one of your models write a better description, with Undo

### Fixed
- OpenClaw: the button Its folder did nothing
- Some models only talked about using tools, in Chat with connectors, when their settings forbade certain words for the agent
- Menus no longer run off the edge of a small window

## 1.4.0

A tidier Agent section, with something to watch while it works, and OpenClaw with your own models.

### New
- Agent: the plan runs from top to bottom when it does not fit across, and nothing is cut off any more, also in small windows
- Agent: a toy to play with below the plan while it works. Hide puts it away
- Agent > OpenClaw: installs OpenClaw, an assistant that keeps working on its own, and runs it with the models on your computer
- Agent: no more warning about full graphics memory on computers where its size is not known

OpenClaw is free software (MIT licence) by the OpenClaw Foundation and is not part of Curlicue: it is downloaded from its makers when you press Install. It runs with your own rights and asks before new commands.

## 1.3.1

Opening Curlicue again right after closing it now works the first time.

### New
- **No more "engine is not running"** when you close the app and open it again at once. It waits until the old one has finished, and new versions show up at the first start
- **Opening it twice** no longer ends the app behind an open window
- **Videos and pictures survive a graphics card that drops out.** When Windows resets the card in the middle ("device lost"), Curlicue makes the video once more in small portions, and begins like that the next time. If that fails too, it says in plain words what helps.

New in 1.3.0: maps in Chat, connectors (MCP), and downloads that go on by themselves.

## 1.3.0

Maps, connectors, and downloads that carry on by themselves.

### New
- **Maps in Chat**: the model shows the places you talk about on a dark map or a satellite picture. Switch it on under Tools
- **Connectors**: give a model the tools of other services and programs (MCP). Pick one from the list or add your own. You are asked before anything is used
- **Downloads go on by themselves** after you close the app, update it, or lose the connection

Maps need the internet. Parts you have seen before also open without it.

## 1.2.1

Web search now finds things on the whole web. It used to look only at news, Wikipedia and Stack Overflow.

### New
- **Search in Chat covers the whole web**: recipes, places, prices, guides. It is free and needs no account
- **It keeps going**: if one search service does not answer, another one takes over
- **It says so** when it did not search, and why

Search is still off until you press it. Your search words then go to Parallel or Exa, see "What goes online" in the README.

## 1.2.0

Models that set themselves up, and picture models in one press.

### New
- **Set it up**: one press makes a model as fast as it can be on your computer. It fetches a predictor, finds the best settings and tests the result
- **Suggested models** are always there under Models, not only at the first start, and come with their predictor if there is room
- **Several downloads** in a row, and ones that were broken off can go on where they stopped
- **Plainer words**: how fast a model writes, and one recommended size instead of a long list
- **Picture models**: one press under Models > For pictures gets everything that drawing needs, also a model that changes photos as you say
- **Delete a model** from your disk, under Details

## 1.1.1

### New
- **Open source**: Curlicue now has a licence, Apache 2.0

## 1.1.0

### New
- **Updates itself**: copies from the zip now find new versions, try them out, and install them when Curlicue is opened
- **A new installer** with a window, a progress bar and the squirrel
- **Windows 10** is supported as well

## 1.0.0

The first release.

### New
- **Chat** with files, pictures, recipes, quizzes, charts and small web pages
- **Private mode**, which saves nothing
- **Image**: make and change pictures, once you add a picture model
- **Agent**: plans, writes and tests small projects in a sandbox
- **Models**: find, download, test and tune them for your hardware
- **Toys** for while you wait
