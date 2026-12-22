# How to use this

Publish:

    git add -A
    git commit -m "New animated profile"
    git pull --rebase
    git push

Then open the Actions tab, wait for "Update profile" to finish, and run `git pull`.

- Choose front-page projects: edit `featured` in config.json (`owner/repo`), commit, push.
- Hide repos from the map: add their names to `hide_from_map`.
- Change the intro line: edit `headline`.
- Refresh now: Actions > Update profile > Run workflow.
- Don't edit README.md by hand; the script rewrites it.
- If the push of the bot fails: Settings > Actions > General > Workflow permissions > Read and write.
