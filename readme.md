# Vision AI Workflow

This repository is organized to support a simple four-step workflow:

1. Create meeting notes from transcripts
2. Create architecture documents from those notes
3. Convert architecture diagrams from `.asc` to `.drawio`
4. Publish the generated Markdown files to Confluence

## Suggested Folder Structure

You can organize each initiative under its own folder. A practical structure is:

```text
meetings/
	tesseract-technical-meeting/
		transcripts/
			2026-04-15.vtt
		notes/
			2026-04-15.md

vision-identity-resolution/
	notes/
	architecture/
		*.md
		diagrams/
			*.asc
			*.drawio
```

Use any structure that stays consistent. The important part is to keep transcripts, notes, and architecture outputs in predictable folders.

## 1. Create Meeting Notes

In VS Code Copilot Chat, select the `meeting-analyst` agent from the agent dropdown.

Then provide either:

- The transcription text directly in chat, or
- A VTT file already stored in this repository under a `transcripts/` folder

Recommended prompt:

```text
Create structured notes in folder meetings/tesseract-technical-meeting/notes, based on transcription file #meetings/tesseract-technical-meeting/transcripts/2026-04-15.vtt.
```

Expected result:

- The agent generates a Markdown notes file in the target `notes/` folder

Example output location:

- `meetings/tesseract-technical-meeting/notes/2026-04-15.md`

## 2. Create Architecture Documents

In VS Code Copilot Chat, select the `the-planner` agent.

Use the meeting notes as the main input, plus any extra references you want, such as:

- Additional notes
- Requirement documents
- Existing diagrams
- Confluence exports
- README files

Recommended prompt:

```text
Create an architecture document based on #meetings/tesseract-technical-meeting/notes/2026-04-15.md and any additional relevant resources in this repository. Save the output under vision-identity-resolution/architecture.
```

Expected result:

- The agent generates one or more Markdown architecture files
- Diagrams may be generated as `.asc` files by default

## 3. Convert Diagrams from `.asc` to `.drawio`

Do this as a separate step. It is possible to ask for `.drawio` during architecture generation, but that tends to produce less reliable results.

Use the `/drawio` prompt in chat after the architecture files already exist.

Recommended prompt:

```text
/drawio change the diagrams from asc to drawio
```

If needed, make the target folder explicit:

```text
/drawio change the diagrams from asc to drawio in vision-identity-resolution/architecture
```

Expected result:

- `.asc` diagrams are converted or recreated as `.drawio`
- Diagram files can then be reviewed and adjusted in draw.io-compatible editors

## 4. Sync Markdown Files to Confluence

If you already have a Confluence destination page or section, you can publish the generated Markdown files with the Confluence sync prompt.

Use a prompt in this format:

```text
/confluence-sync publish the #vision-identity-resolution/architecture/your-file.md to confluence space id 4670717952 and parent id 5288132628
```

You can also publish multiple files in one request:

```text
/confluence-sync publish the #vision-identity-resolution/architecture/overview.md and #vision-identity-resolution/architecture/details.md to confluence space id 4670717952 and parent id 5288132628
```

Notes:

- `space id` is the Confluence space identifier
- `parent id` is the parent item in the Confluence page tree
- If the Markdown file already contains Confluence metadata, the sync flow can update the existing page instead of creating a new one

## End-to-End Example

1. Generate notes:

```text
Agent: meeting-analyst
Create structured notes in folder meetings/tesseract-technical-meeting/notes, based on transcription file #meetings/tesseract-technical-meeting/transcripts/2026-04-15.vtt.
```

2. Generate architecture:

```text
Agent: the-planner
Create an architecture document based on #meetings/tesseract-technical-meeting/notes/2026-04-15.md and save the output under vision-identity-resolution/architecture.
```

3. Convert diagrams:

```text
/drawio change the diagrams from asc to drawio in vision-identity-resolution/architecture
```

4. Publish to Confluence:

```text
/confluence-sync publish the #vision-identity-resolution/architecture/overview.md to confluence space id 4670717952 and parent id 5288132628
```

## Practical Guidance

- Keep one transcript file per meeting in `transcripts/`
- Keep one notes file per meeting in `notes/`
- Store architecture outputs in a dedicated project folder instead of mixing them into `meetings/`
- Convert diagrams after the architecture content is stable
- Publish only the Markdown files you want to expose in Confluence
