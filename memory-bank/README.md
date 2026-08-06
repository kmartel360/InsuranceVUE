# Memory Bank (Insurance Client Management)

This folder is the project’s **source of truth** for how the system behaves across:

- API contracts (request/response shapes, headers, errors)
- Cross-cutting patterns (auth, pagination, optimistic locking)
- Integrations (frontend ↔ backend expectations)
- Feature deep-dives for tricky/fragile areas

## How to use

- If you change an API route or schema, update the corresponding page under [memory-bank/api/](api/).
- If you introduce a new cross-cutting behavior (headers, error shapes, versioning), update [systemPatterns.md](systemPatterns.md).
- If an integration bug happens (mismatch, parsing, etc.), capture it under [memory-bank/integrations/](integrations/) as a short “gotcha” writeup.

## Index

- Project: [projectbrief.md](projectbrief.md), [productContext.md](productContext.md)
- Architecture & conventions: [systemPatterns.md](systemPatterns.md), [techContext.md](techContext.md)
- Current state: [activeContext.md](activeContext.md), [progress.md](progress.md)
- Tasks: [tasks/_index.md](tasks/_index.md)
- API contracts: [api/overview.md](api/overview.md) and [memory-bank/api/](api/)
- Model rules: [models/README.md](models/README.md)
- Integration specs: [integrations/README.md](integrations/README.md)
- Feature deep-dives: [features/README.md](features/README.md)
- Maintenance: [maintenance/README.md](maintenance/README.md)

## Quick Reference Guides

- 📄 **[TEMPLATE_SYSTEM_SUMMARY.md](TEMPLATE_SYSTEM_SUMMARY.md)** - Complete template & document generation system overview
- 📱 **[android/document-generation.md](android/document-generation.md)** - Android app document generation implementation ✨ **NEW**
