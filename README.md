# Govt Exam Prep posts

Posts for [govtexamprep.mypixelogs.com](https://govtexamprep.mypixelogs.com) on Telegram, Instagram and YouTube: 8 AM quiz, 1 PM answers, 8 PM tricky question (India time).

- `posts/` holds each post: cards, video and captions (`posts.json`).
- `approved.json` lists the posts that may go out. A post that changes after approval is held back.
- `config.json` has the main switch, `"live"`. While it is `false`, nothing is posted.
- A platform whose key is not in the secrets yet is left out. It joins from the next post after its key is in; old posts are not sent late.
- `state/posted.json` records what went out, so nothing is posted twice.
- **Actions > Clock** starts Post near each slot, because GitHub's own timer can be hours late. It waits in the environments `wait-30`, `wait-120` and `wait-360`, and ends after 28 February 2027.
- **Actions > Post** sends what is due. **Actions > Test (posts nothing)** checks the keys and every post.

Before each post, the files are compared with the approved ones and the question is compared with the live site. If anything differs, the post is held back and an issue is opened here.

Keys are only in **Settings > Secrets and variables > Actions**. Instagram goes through Buffer. `"switched_off"` in `config.json` leaves a platform out even when its key is there.

**To stop all posting at once:** Actions > Post > ⋯ > Disable workflow. To stop the clock, the same under Clock.

Music in the videos: own tunes, played with the Fluid R3 GM sound set (MIT licence, © 2000-2002, 2008 Frank Wen).
