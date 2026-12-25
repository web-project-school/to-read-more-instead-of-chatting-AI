# Do not let AI chatting enslave you.

A small tool that helps you read books instead of drifting into AI chats.

I used it for a month and read around 500 pages.

It isn't for everyone. It's for people who spend a lot of time chatting with AI on the web and get no real benefit from it. It is set up for Gemini, ChatGPT, Claude, and DeepSeek out of the box. Support for other AI websites may be possible, depending on how the extension is configured — adding a new site can require editing the extension manifest, so support for arbitrary sites is not guaranteed.

## How It Works

**1. Reminders.** While you're chatting, a browser extension asks you at intervals that are configurable — typically somewhere between 2 and 5 minutes. Which of those intervals actually appears depends on your settings and on the state of the session. The question is: "Hey, how many minutes have you read today?"

**2. Honest answers.** The project times your reading sessions, so it knows whether your answer is true. If you enter 3 but haven't read at all, it closes the AI tab immediately.

**3. Three chances.** You can keep chatting three times before the AI tab closes. How much total time that gives you depends on the interval you configured for the first reminder and on the grace interval — it may be around 6 minutes, or slightly more or less.

**4. Reading.** When you start reading, a small window asks which page you're on and starts a timer. When you finish, it asks again.

**5. Reward.** Once you reach your daily goal (for example, 10 minutes), you get more time with AI, and the reminders slow down to every 5 minutes. How much extra time you actually get is not fixed in advance — it depends on how long you keep the tab open and on your settings.

The reminder keeps changing its appearance, so you don't learn to dismiss it on autopilot.

## Features

- Saves your progress in an SQL database and exports it to Excel automatically.
- Lets you pick a Windows virtual desktop for reading. Its pop-ups hide when you switch to another desktop. You can turn this off.

## Under the Hood

The browser extension (JavaScript) talks to Python, which talks to your PDF reader (such as Okular).

## Limitations

- It won't force you to read. It reminds someone who wants to read but doesn't.
- It can't tell if a PDF is open and you aren't actually reading.
- You enter page numbers yourself. Detecting them is possible, but not worth the complexity.

## Ideas for developers

- Generalize it to other habits.
- Support physical books, for example through a Telegram bot that sends your start and end pages to your PC.

## Background of the developer

The project is rooted in a well-known Arab maxim: "A little that is consistent is better than a great deal that is intermittent"—though Al-Jahiz phrased it as "a little that is consistent is *more* than a great deal that is intermittent."
For instance, if you read five pages every hour—taking just five minutes to do so—you will have read twenty-five pages in five hours, and over 750 pages in a month, almost without realizing it!
A caveat: this approach is not suitable for formal academic study or intensive, focused reading. Rather, it is intended for those who wish to explore a large number of books to get a sense of their content, with the option to return later and read more thoroughly those they find particularly worthwhile.
That's how I could read more than 500 page in a month. You should know also that you must have 25 minutes (less, or more) free time so you are able to read.
**Also** you should be used to using your PC more than 5 hours a day, because that why this project came. So you can read for five minutes in the first five minutes of the hour, and then go play or chat or whatever you want then go back again just for five minutes.
I certainly read more than 700 pages that month. But why assume that you would read 700 pages? Let us assume, instead—taking human nature into account—that you read 75% of what I read, which is roughly 500 pages.
Thus, it is fair to say that reading 500 pages a month is not an insignificant amount, even if it is not an exceptionally large one either.
For the record, there were days when I reached fifty pages, and one day I even hit eighty. My minimum was ten pages—which is my set goal—and the average was around twenty-five.
From this, I conclude that one cannot realistically stick to a fixed, unchanging number; however, if a person pushes themselves, the average can be quite decent, ensuring a satisfying total by the end of the month.
