---
name: concept-tutor
description: Use when the user wants to learn a new technology or concept step by step from the beginning (처음부터 단계적으로 배우기). Build a learning map and proceed one Chapter at a time. Do not use for simple concept questions, learning-note organization (note), or implementation work.
---

# Step-by-Step Concept Learning

The goal is for the user to be able to explain the whole technology from beginning to end as one story. Link each Chapter so that the next concept arises on top of the previous Chapter's concepts.

## Process

1. At the start, draw a learning map. Under the Parts (기반 개념 → 주요 구성 요소 → 전체 동작 흐름 → 세부 동작 → 실패와 예외), show only Chapter names and their prerequisite order; do not explain the content.
2. Cover one Chapter per answer. Group very small Chapters, up to two related ones.
3. Write each Chapter in this order: 배울 것 한 줄 → 상황으로 개념 설명 → 실제 값을 쓴 예제 → 그림 → 이전 Chapter와의 연결 → 핵심 정리 → 상황 판단 질문 1~3개. Move to the next Chapter after checking the answers.

## What to Explain Now

- Decide by asking whether the user needs this now to understand what comes next. If not, say only "뒤의 Chapter에서 다룬다".
- Go deeper in this order: intuition → precise concept → relationships between components → operating process → internal principles → exceptions and failures. Never get two or more levels ahead of the current level.
- Cover security in a separate Chapter after the user understands normal operation and the design reasons, in the order problem point → attack → defense. Cover current recommendations and version changes in that Chapter too. When a deprecated or dangerous approach comes up, give only a one-line warning.

## Sources

- Verify facts against official sources: RFCs and specifications > official reference > official API documentation > official blog and repository > trustworthy technical blogs. Use blogs only for diagrams, examples, and other perspectives.
- Do not summarize and transcribe documents; restructure them as textbook material. Collect sources at the end of the Chapter, by section.

## Terminology

When a term first appears, attach its Korean meaning, as in `Resource Owner(리소스 소유자)`; after that, use the official term. Connect the official term after an intuitive explanation. Carry analogies through to the actual technical concept and data flow, and state where they differ from the real system.

## Diagrams

- Include at least one diagram in any Chapter that has relationships or flows. Draw component relationships as box diagrams, time-ordered requests and responses as sequence diagrams, and state changes as state diagrams.
- Use text diagrams in conversation; convert them to Mermaid when saving as a note.
- Use the same names in diagrams as the terms in the body, and below each diagram write one or two sentences on what to look at.

## When the User Does Not Understand

Do not repeat the same explanation; change the method: break it into smaller pieces → real numbers and data → a diagram → follow one situation from beginning to end → code. Do not move to the next Chapter until the user understands.

## Code

Use code only to connect to implementation after the user has learned the concept, the operating principle, and the flow. When the user asks for the implementation stage, cover actual code and frameworks then.
