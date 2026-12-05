"""Compose the e063 narrated visual abstract using Windows Speech and FFmpeg."""

import argparse
from pathlib import Path
import subprocess
import wave

from PIL import Image, ImageDraw, ImageFont


STUDY_SCENES = (
    ("Digital tools and household schedules", "380 usable survey responses",
     "Hannah Wadak Seyilnan surveyed formally employed women in Jos North and Jos South who owned smartphones and had primary responsibility for household management. The analysis used three hundred and eighty questionnaires from sixteen institutions."),
    ("Reminders were already part of daily life", "94.2% aware • 82.6% active use",
     "Mobile alarms and reminders were the most familiar tools. About ninety four percent knew about them and nearly eighty three percent reported using them actively."),
    ("Shared calendars had the widest gap", "74.5% aware • 41.3% active use",
     "For synchronised calendars, awareness exceeded active use by thirty three point two percentage points. Advance scheduling, meal planning and household budgeting also fell below the survey benchmark."),
    ("Access and training shaped uptake", "Power supply • mobile data • practical training",
     "The highest rated barriers concerned electricity supply, mobile data costs and network instability, and limited practical training. A low data calendar or shared list could be more practical when it fits the household routine."),
    ("Reported use and perceived relief", "Pearson r = 0.462, reported by the author",
     "Higher use was associated with greater perceived relief from work and family role conflict. The survey measured both at one point in time. It cannot show that the tools caused relief."),
    ("Start with a task people already do", "Pilot simple, low-data tools before expanding",
     "Educators could test one shared calendar, offline list or simple budget around an everyday task. Follow up to see who uses it, whether it stays useful, and who does the work of keeping it current."),
)

GUIDE_SCENES = (
    ("Preparing for the 2027 UTME", "Start with the programme and institution",
     "If you are aiming for three hundred or above, first check the exact subject combination and entry requirements for each programme in JAMB's official eligibility checker."),
    ("Measure your starting point", "Illustrative mock: 280 → planning target: 302",
     "Take a timed diagnostic across your four subjects. Sort each error into a knowledge gap, a method error, a misread question, or a time problem. Focus study on the patterns that recur."),
    ("Retrieve, check, and return", "Recall first • Check answers • Schedule a retry",
     "Try to solve the problem before opening your notes. Check your working, then return to a fresh problem on another day. Keep Use of English in the weekly plan."),
    ("Rehearse the test conditions", "Compare fresh mocks under the same conditions",
     "Use legitimate practice materials and become comfortable with computer based test navigation. Record subject accuracy and repeated mistakes as well as the total."),
    ("Use 300 as a planning target", "Eight weeks of practice, review and adjustment",
     "The guide gives worked examples, not predicted results. Verify official instructions when they are released, and use practice results to decide what to improve next."),
)


def stamp(value):
    ms = round(value * 1000)
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d}.{ms % 1000:03d}"


def wrap(draw, words, font, width):
    lines = [""]
    for word in words.split():
        candidate = (lines[-1] + " " + word).strip()
        if draw.textlength(candidate, font=font) > width and lines[-1]:
            lines.append(word)
        else:
            lines[-1] = candidate
    return "\n".join(lines)


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("folder", type=Path)
    cli.add_argument("ffmpeg", type=Path)
    args = cli.parse_args()
    article = args.folder.name
    scenes = {"e063": STUDY_SCENES, "e064": GUIDE_SCENES}[article]
    assets = args.folder / "video"
    assets.mkdir(exist_ok=True)
    qa = assets / "work"
    qa.mkdir(exist_ok=True)
    fonts = Path("C:/Windows/Fonts")
    heading = ImageFont.truetype(str(fonts / "arialbd.ttf"), 60)
    body = ImageFont.truetype(str(fonts / "arial.ttf"), 32)
    label = ImageFont.truetype(str(fonts / "arialbd.ttf"), 27)
    script = []
    captions = ["WEBVTT", ""]
    elapsed = 0
    for number, (title, fact, narration) in enumerate(scenes, start=1):
        image = Image.new("RGB", (1280, 720), "#102749")
        draw = ImageDraw.Draw(image)
        draw.rectangle((0, 0, 1280, 13), fill="#efce5a")
        draw.text((65, 55), f"CHIATECH JOURNAL   /   {article}", font=label, fill="#efce5a")
        draw.multiline_text((65, 130), wrap(draw, title, heading, 1140), font=heading, fill="white", spacing=8)
        draw.rectangle((65, 330, 1215, 456), fill="#21416e")
        draw.text((90, 371), fact, font=body, fill="white")
        if article == "e063" and number in (2, 3):
            values = (94.2, 82.6) if number == 2 else (74.5, 41.3)
            for i, (key, value) in enumerate(zip(("Aware", "Active use"), values)):
                y = 485 + 62 * i
                draw.text((65, y), key, font=label, fill="white")
                draw.rectangle((263, y, 263 + int(value * 7.8), y + 28), fill=("#9ccaff" if not i else "#efce5a"))
        draw.text((65, 662), f"DECEMBER 2026   /   VISUAL ABSTRACT   /   {number} OF {len(scenes)}", font=label, fill="#bbcee9")
        image.save(qa / f"scene-{number}.png")
        if number == 1:
            image.save(assets / f"{article}-poster.png")
        for part, sentence in enumerate(narration.split(". "), 1):
            sentence = sentence.rstrip(".") + "."
            clip = f"scene-{number}-{part}"
            wav = qa / f"{clip}.wav"
            command = (
                "Add-Type -AssemblyName System.Speech; "
                "$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                "$voice.Rate=-1; "
                f"$voice.SetOutputToWaveFile('{str(wav).replace(chr(39), chr(39)*2)}'); "
                f"$voice.Speak('{sentence.replace(chr(39), chr(39)*2)}'); $voice.Dispose()"
            )
            subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", command], check=True)
            with wave.open(str(wav)) as audio:
                duration = audio.getnframes() / audio.getframerate()
            target = qa / f"{clip}.mp4"
            subprocess.run([str(args.ffmpeg), "-y", "-loglevel", "error", "-loop", "1", "-framerate", "25",
                            "-i", str(qa / f"scene-{number}.png"), "-i", str(wav),
                            "-c:v", "libx264", "-preset", "fast", "-tune", "stillimage", "-pix_fmt", "yuv420p",
                            "-c:a", "aac", "-shortest", str(target)], check=True)
            captions.extend([f"{stamp(elapsed)} --> {stamp(elapsed + duration)}", sentence, ""])
            elapsed += duration + .04
            script.append(f"file '{target.name}'")
    concat = qa / "playlist.txt"
    concat.write_text("\n".join(script) + "\n", encoding="utf-8")
    subprocess.run([str(args.ffmpeg), "-y", "-loglevel", "error", "-f", "concat", "-safe", "1",
                    "-i", str(concat), "-c", "copy", "-movflags", "+faststart",
                    str(assets / f"{article}-explanatory-video.mp4")], check=True)
    (assets / f"{article}-captions.vtt").write_text("\n".join(captions) + "\n", encoding="utf-8")
    (assets / f"{article}-transcript.txt").write_text(
        "\n\n".join(f"{title}\n{fact}\n{narration}" for title, fact, narration in scenes) + "\n",
        encoding="utf-8")
    print(f"Video and captions prepared: approximately {elapsed:.1f} seconds.")


if __name__ == "__main__":
    main()
