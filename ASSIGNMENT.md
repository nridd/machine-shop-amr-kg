# Data Mining Course Project: Assignment Brief

Copied from the course's Blackboard page (GVSU).

## Project Option: Spatial Data Fusion & AI for Impact

Spatial data is everywhere: location, movement patterns, neighborhood characteristics, environmental factors. This track encourages projects that fuse multiple spatial datasets to answer practical questions, uncover hidden trends, or build tools that support decision-making.

Choose one of the following topics.

### 1. Spatial Data Analyst Path
**Goal:** Combine spatial datasets to extract new insights about a real-world phenomenon.

- **Task:** Collect at least two spatial datasets (e.g., school locations + census demographics, public transit stops + neighborhood crime rates, or air quality + hospital admissions).
- **Requirement:** Merge/join your datasets in Python (e.g., with Pandas, Geopandas). Visualize spatial correlations (maps, heatmaps, joint plots) and reflect on challenges in aligning data (different coordinate systems, resolutions, missingness). Optionally, discuss how AI or ML might automate data alignment or prediction in future work.

### 2. Spatial Knowledge Graph Builder Path  ← **chosen**
**Goal:** Structure spatial relationships for richer data analysis.

- **Task:** Take raw spatial data (e.g., city zoning maps, OpenStreetMap features, or a CSV of events tagged by geographic coordinates) and turn it into a knowledge graph, mapping entities (e.g., schools, parks) and their spatial relationships (nearby, within, connected).
- **Requirement:** Use Python's `networkx` or similar libraries to build and visualize your graph. Discuss potential applications for search, recommendation systems, or supporting community planning.

### 3. AI Application Engineer for Spatial Learning Path
**Goal:** Prototype an interactive or intelligent tool that uses fused spatial data.

- **Task:** Develop a simple tool or dashboard that helps users (students, planners, business owners) make decisions using fused spatial datasets (e.g., safe route planner, resource allocation map, neighborhood feature recommender).
- **Requirement:** Build a working demo (Jupyter, Streamlit, or Google Colab). Incorporate at least two sources of spatial data and demonstrate how fusion enhances the tool's value.

### How to choose
Write: "I, [Your Name], choose Project Topic, [number and name of the topic]."

---

## Milestone: Literature Review & Paper Presentation

### Phase 1: Paper selection
Identify at least one foundational paper as the primary reference for the project. It must meet at least one of:

1. **Top-tier conference:** published at ACM SIGKDD.
2. **High impact:** 100+ citations (verified on Google Scholar).
3. **Prestigious venue:** Nature, Science, or any journal with Impact Factor > 5.

### Phase 2: Video (~5 minutes)
A "deep dive" into the paper for the class, covering:

- **The Why:** Why this paper, and how it relates to the project's goals.
- **The Logic:** The problem the authors solved and their core methodology.
- **The Findings:** Key results or contributions.
- **The Critique:** Strengths and limitations in the context of this project.

**Submission:**
- Screencast (Zoom recording or PPT) of slides with audio narration.
- Full APA/IEEE citation of the paper at the beginning of the video.
- Record (preferably Zoom), upload to Panopto (gvsu.hosted.panopto.com), submit the link, and grant the instructor access.

**Tips:** Find the journal's IF on its "About" page or via Journal Citation Reports. Use diagrams, charts, or pseudocode from the paper rather than just reading it. An example submission is in the Module 9 reading.

---

## Project Expectations

### Purpose
Apply the course's concepts and techniques to a novel problem, showing originality, technical rigor, and clear communication. Advanced methods beyond the course are welcome, but all work must be your own. Directly replicating existing analyses (e.g., Kaggle solutions) without substantial innovation is academic misconduct.

### Final project presentation video
- Upload to Panopto ([how to upload](https://services.gvsu.edu/TDClient/60/Portal/KB/ArticleDet?ID=6657)); grant the instructor **and all students** access.
- Post the link in the discussion.
- **Content:** research problem, methodology, key findings, and a brief demo of the code.
- **Participation:** reply to another student's post with feedback (good points and improvements) and at least one question.

**Due:** video post by **Friday 11:59 PM EST**; reply to another presentation by **Sunday 11:59 PM EST**.

### Final project report
Conference-style paper (e.g., [KDD 2025 Applied Data Science track format](https://kdd2025.kdd.org/applied-data-science-ads-track-papers-2/)), sections:

1. Abstract
2. Introduction & Problem Statement
3. Related Work
4. Methodology
5. Experiments & Results
6. Discussion & Limitations
7. Conclusion & Future Work
8. References (APA or IEEE)

- **Length:** about 4–8 pages, excluding references.
- **Content:** state problem, motivation, and objectives; describe and justify the approach; present results with tables, figures, and statistical analysis; discuss limitations and improvements.
- **Code repository:** active link to GitHub (or equivalent) in the report, with access granted. Must contain all source code, preprocessing scripts, and reproduction instructions.
- **Citations:** list all tutorials, datasets, and external resources with active links.

**Due:** report by **Sunday 11:59 PM EST**. No extensions.

Upload the PDF report **and all project files** used (.csv, .xlsx, Tableau workbooks, .py/.r files, etc.).

### Academic integrity
Replicating existing solutions without substantial innovation is prohibited.
