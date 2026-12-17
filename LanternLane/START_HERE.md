# Lantern Lane
### লণ্ঠন গলি • Bangla 3D storytelling kit

Unzip the complete folder before starting. Open **LanternLane** as the project folder in Google Antigravity. Paste the contents of **FIRST_PROMPT.txt** into its agent chat. No subscription, API key or third-party 3D asset is needed to run the included Python scripts locally. Antigravity itself is a separate app.

**Watch first.** Open `previews/Pilot.mp4`. This 48-second draft has burned-in Bangla subtitles, a separate English subtitle track, music and sound effects. The cast has no recorded speech yet. A second, clean preview with selectable subtitles lives at `output/wallet/draft.mp4`. Use `previews/Cast.png` as your visual reference.

**Edit immediately.** Open `output/wallet/Episode.blend` in Blender and press Space to preview the animation. Use the camera view and Material Preview to see colors. This is a visual timeline. The separate audio stems are in the same folder. The command line combines them into the final MP4. For direct Blender editing, use **Save As** to make `Manual.blend` beside the episode first. Automatic builds overwrite Episode.blend.

**Create a new story.** Duplicate `episodes/hello.json`, rename the file and change its internal id to the same name. Use the guide in `docs/Directing.md`. The 9-second scene demonstrates simple walking, two cameras, two dialogue cues and a meow. The 48-second scene demonstrates prop staging, pose changes, and 13 shots.

**Record dialogue.** Open `record.html` in a desktop browser. The pilot cues are loaded by default. Choose your episode JSON for any other project or after changing the pilot. Record and download each take into `voices/<episode id>/` with the names shown. Then build and render again. See README for microphone and audio options.

**বাংলায় শুরু করুন**  
প্রথমে ZIP ফাইলটি আনজিপ করুন। অ্যান্টিগ্র্যাভিটিতে পুরো LanternLane ফোল্ডারটি খুলুন। FIRST_PROMPT.txt ফাইলের লেখাটি এজেন্টকে দিন। পাইলট ভিডিওতে বাংলা সাবটাইটেল আছে। সংলাপ নিজের কণ্ঠে রেকর্ড করে নির্দিষ্ট ফোল্ডারে রাখুন। চূড়ান্ত রেন্ডারের আগে প্রতিটি শট দেখে নিন।
