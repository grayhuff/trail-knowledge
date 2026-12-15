# Trail Knowledge

[Try the live app](https://trail-knowledge.streamlit.app/)

A local Appalachian trail assistant that shows the source behind an answer. Ask about a permit, a park rule, wildlife guidance or a published trail detail. Open the citation to compare the indexed field note with an excerpt from the publisher. Questions that need current conditions link to official notices.

The December 14, 2026 snapshot includes 151 reviewed passages from 94 sources across twelve areas. It covers Great Smoky Mountains, Shenandoah, Linville Gorge, Grandfather Mountain, Grayson Highlands, Mount Jefferson, Hanging Rock, Pilot Mountain, New River Gorge, Shining Rock & Black Balsam, Mount Mitchell and Stone Mountain. It runs on a CPU without an API key.

[Watch the 26-second walkthrough](docs/demo.mp4)

![A trail question answered with a link to the park’s pet guidance](docs/field-guide.webp)

## Run on a Mac

Unzip the project. With Python 3.11 or 3.12 installed, run this from the project folder in Terminal.

```sh
bash run.command
```

The launcher creates a virtual environment, installs the Python dependencies, verifies or downloads the encoder and starts Streamlit. On first launch you need internet access for packages and models. Subsequent queries run locally. The app prints its localhost address.

## Run from Python

These commands work with a Python 3.11 or 3.12 virtual environment on macOS or Linux. On Windows, activate the environment with `.venv\Scripts\activate` before running the same Python commands.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python scripts/setup_models.py
python -m streamlit run app.py
```

The base version retrieves reviewed notes with BGE and BM25 and returns a directly cited answer. To enable the local generative model, run the following inside the same environment, then restart Streamlit. The sidebar exposes a switch for comparing answers. The writer dependency may require a C++ toolchain when a compatible wheel is unavailable.

```sh
python -m pip install -r requirements-writer.txt
python scripts/setup_models.py --with-writer
python -m streamlit run app.py
```

Model downloads are approximately 67 MB for the encoder alone or 655 MB total with Qwen and the entailment verifier. Each file is pinned by revision and SHA-256 in [the model manifest](data/models.json). An interrupted download can be retried. The project ZIP excludes weights.

## Try it

Select **Hanging Rock State Park** and open **Plan your visit** for entrance fees, trailhead parking and popular hikes. Try “Where do I park for Lower Cascades?” in the chat. Routes are labeled *featured* when the sources give no popularity rating.

Select **Grayson Highlands** and ask “Can I sleep in my car in the backpacker lot?” Open **Inspect source passage** to see the publisher excerpt, editorial note, review date and source link. Then ask “Is the lot full today?” to see how the app handles information a snapshot cannot establish.

To query the same engine from a terminal, run the following.

```sh
python ask.py grayson "Can I feed the wild ponies?"
python ask.py shenandoah "Do I need a ticket for Old Rag in July?" --writer
```

## Data and retrieval

[Architecture and tradeoffs](docs/architecture.md) describes the question routing, park filter, two retrieval paths, rank fusion and optional Qwen generation. Each park links to its official notices. For the three national parks (Great Smoky Mountains, Shenandoah and New River Gorge), setting the optional `NPS_API_KEY` environment variable enables a sidebar button for fetching NPS alerts with a retrieval timestamp. For North Carolina State Parks, Virginia State Parks and U.S. Forest Service areas, a **Load live notices** button parses active alert banners directly from the official agency page. An empty feed does not establish that every trail is open.

The [source manifest](data/sources.tsv) records park, publisher URL, review date and publisher date where available. The [passage table](data/passages.tsv) stores the searchable notes and short publisher excerpts. The visitor map for Linville Gorge is dated 2009 and is used for trailhead directions and navigation guidance. The overnight permit entry comes from Recreation.gov.

To prepare a new source, register its public official URL in the manifest. Install the audit dependencies and run the ingestion command with its source ID. HTML sections and PDF pages become reviewable candidate chunks. Check scope, dates and qualifiers against the original, then add approved notes with unique IDs to the passage table. The next question after a source or passage edit rebuilds the cached index from the updated tables. The audit reports changed excerpts for review.

```sh
python -m pip install -r requirements-audit.txt
python scripts/ingest.py smokies-pets > candidate-passages.tsv
python scripts/audit_sources.py
```

During the original 22-source build the automated check matched every excerpt on the 21 pages it could fetch directly. Recreation.gov returned HTTP 403 to the script. The three Linville permit excerpts were checked against the public listing separately. A future audit may require the same manual step.

## Evaluation

Use the 12 development questions to tune the app. The original 37 test cases include 25 questions with expected passages and 12 requiring a referral or abstention. Separate splits cover subsequent expansions (`coverage`, `expansion` and `tier1`). Each run records passage IDs, expected facts, answers and individual misses.

```sh
python evaluate.py --split dev
python evaluate.py --split coverage
python evaluate.py --split expansion
python evaluate.py --split tier1
python evaluate.py --split test --save eval/local-results.json
python evaluate.py --split test --writer models/qwen.gguf --save eval/local-writer-results.json
python -m unittest discover -s tests -v
```

See [results and failure analysis](docs/evaluation.md) for the vector-only comparison, the original held-out results and the subsequent regression passes.

## Limits

The corpus is a dated selection of park guidance. Coverage varies by topic and area. Source citations identify the evidence used, but a source can still be irrelevant or an automatic entailment check can miss an error. The app does not forecast trail conditions or confirm reservations. General visitor questions can return several cited notes about one park. Ask about one area at a time.

See the [development references](docs/skills.md) for the design and engineering guidance used in the build.

## Park photography

The park photographs are cropped and resized for the banner. Each adapted photograph retains the terms shown below.

| Hiking area | View and photographer | Photo terms |
| --- | --- | --- |
| Great Smoky Mountains | [Mount Le Conte · National Park Service](https://www.nps.gov/grsm/learn/nature/mountains.htm) | [NPS image use](https://www.nps.gov/aboutus/disclaimer.htm) |
| Shenandoah | [Range View Overlook · G. Edward Johnson](https://commons.wikimedia.org/wiki/File:2006-08-13_12-17-03_Range_View_Overlook_looking_south_Shenandoah_National_Park_VA.jpg) | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| Linville Gorge | [Table Rock from the Chimneys · Omarcheeseboro](https://commons.wikimedia.org/wiki/File:TableRockNC.JPG) | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) |
| Grandfather Mountain | [View from Grandmother Mountain · Ken Thomas](https://commons.wikimedia.org/wiki/File:Grandfather_Mountain_Pano-27527.jpg) | Public domain |
| Grayson Highlands | [Wilburn Ridge · Ken Thomas](https://commons.wikimedia.org/wiki/File:Grayson_Highlands_State_Park-27527.jpg) | Public domain |
| Mount Jefferson | [West Jefferson from Mount Jefferson · Ken Thomas](https://commons.wikimedia.org/wiki/File:Mount_Jefferson-27527-2.jpg) | Public domain |
| Hanging Rock | [View from Hanging Rock · Myoder006](https://commons.wikimedia.org/wiki/File:View_from_Hanging_Rock.jpg) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| Pilot Mountain | [Big Pinnacle · AnDrew McKenzie](https://commons.wikimedia.org/wiki/File:Big_Pinnacle_of_Pilot_Mountain.jpg) | [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) |
| New River Gorge | [New River Gorge Bridge · JaGa](https://commons.wikimedia.org/wiki/File:New_River_Gorge_Bridge_straight.jpg) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| Shining Rock & Black Balsam | [Shining Rock from Haywood-Jackson Overlook · Thomson200](https://commons.wikimedia.org/wiki/File:Shining_Rock_from_Haywood-Jackson_Overlook,_October_2016.jpg) | [CC0 1.0](https://creativecommons.org/publicdomain/zero/1.0/) |
| Mount Mitchell | [View southwest from Mount Mitchell · Ken Thomas](https://commons.wikimedia.org/wiki/File:Mount_Mitchell-27527.jpg) | Public domain |
| Stone Mountain | [Stone Mountain granite dome · Chrishash1991](https://commons.wikimedia.org/wiki/File:StoneMountain3.jpg) | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
