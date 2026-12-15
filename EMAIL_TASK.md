# Daily task: add ParentSquare posts from Gmail

ParentSquare blocks automated sign-ins from cloud servers (since Nov 19, 2026),
so posts come from the notification emails in Joe's Gmail instead. A Claude
scheduled task does this every evening:

1. Search Gmail: `from:donotreply@parentsquare.com newer_than:3d`.
   Skip anything that is personal rather than a school post:
   - subjects starting "Signature required", "New message from", or containing a student's name
   - emails starting "Reminder that ... shared a sign up"
   - anything from `pleasereply+...@parentsquare.com` (private chats)
2. Read each remaining email (plain text). Two layouts:
   - **Daily digest** (subject "<date> Digest: ..."): numbered posts, each with
     a title line, a "Posted by NAME on WEEKDAY, Mon D at H:MM AM/PM in GROUP"
     line, the body, then a link `https://www.parentsquare.com/feeds/<NUMBER>?s=...`.
   - **Single post**: "NAME posted in GROUP", then the title, the body and the
     same kind of link. Posted time = the email's date, in Eastern time.
   - School: the digest/sender name ("Jack Jackter Intermediate School",
     "William J. Johnston Middle School" or "Colchester Public Schools").
3. Write `/tmp/ps_input.json` (outside the repo, never committed): a list of
   `{"post_id": "<NUMBER from the feeds link>", "school": "...", "title": "...",
   "posted": "YYYY-MM-DDTHH:MM" (Eastern), "lines": [...]}`.
   - `post_id` is only the digits after `/feeds/`. Never copy the `?s=...` part:
     it is a personal sign-in token.
   - `lines`: copy, word for word, only the body lines under 160 characters that
     contain a date (e.g. `12/17/26: Winter Band Concert, 7:00 PM @ BA`,
     `Friday December 18th - ...`). If items are listed under a dated heading,
     write each as `<heading date> - <item>`. Skip "Day N Schedule" lines,
     links, phone numbers and email addresses. Use `[]` if there are none.
4. In a clone of `JoeSzydlowski/colchester-school-calendar` (main branch):
   `pip install -r requirements.txt`, then `python email_posts.py /tmp/ps_input.json`.
   It merges into `posts_feed.json` and refuses to write if a token slipped in.
5. Commit `posts_feed.json` with the message "Update ParentSquare posts from email"
   and push to `main`, even when no new posts were found, so the "updated" time
   stays fresh. The push rebuilds the site. If the site has not been updated
   from email for over 3 days, the GitHub run fails and GitHub emails Joe.
