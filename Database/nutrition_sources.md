# NutriGoa Nutrition Sources

## Source

Indian Nutrient Databank (INDB), Anuvaad Solutions,
November 2024 release.

https://www.anuvaad.org.in/indian-nutrient-databank/

Methodology:
https://www.anuvaad.org.in/methodology/

Source workbook SHA-256:
c39023890f45b86b7f68578a4f740c5772234402111054c28a7a867d8dda25d9

## Limitations

Values are reference recipe estimates per 100 g.
Exact ingredients, oil quantities and cooked yields
are not independently verified.

The application must not imply that a photograph
determines actual portion weight or nutrient content.

Goan fish curry and Sol Kadhi are documented separately
in nutrition_phase1_regional_sources.md.

## Database setup

For a fresh database, apply the food schema and base
catalogue seed before the following nutrition scripts:

1. nutrition_seed.sql
2. nutrition_phase1_regional_seed.sql

Both nutrition scripts preserve existing records.

Review source redistribution terms before publishing
the original nutrient database workbook.
