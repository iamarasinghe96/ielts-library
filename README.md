# IELTS GT mock tests — library

- **Root `*.json`**: the tests (208 listening, 126 GT reading, Task 1 letters). The app downloads only new or changed files.
- **`app/`**: the app itself. `app/version.txt` holds the build id; the loader file people keep on their computer (`IELTS GT Mock.html`) checks it each time it opens and downloads `app/app.html` only when the version changed.
- **`source/`**: what the app is built from.

## Releasing an app change
```
python3 source/make_release.py source/site /tmp/rel
cp /tmp/rel/app/app.html /tmp/rel/app/version.txt app/
git commit -am "App update" && git push
```
`/tmp/rel/IELTS GT Mock.html` is the loader. It only needs handing out again if the loader itself changes.

## Converting tests
`python3 source/conv/convert.py <folder of downloaded .txt pages> <folder of answer keys> <out folder>`
