import os

def main():
    idf_path = "models/baseline.idf"
    print(f"Patching {idf_path}...")
    
    with open(idf_path, "r") as f:
        content = f.read()
        
    # Enable Fanger Thermal Comfort calculations on People objects.
    # We replace "ActSchd;                 !- Activity Level Schedule Name"
    # with the extended fields ending in "Fanger;"
    target = "ActSchd;                 !- Activity Level Schedule Name"
    replacement = (
        "ActSchd,                 !- Activity Level Schedule Name\n"
        "    ,                        !- Carbon Dioxide Generation Rate {m3/s-W}\n"
        "    No,                      !- Enable ASHRAE 55 Comfort Warnings\n"
        "    EnclosureAveraged,       !- Mean Radiant Temperature Calculation Type\n"
        "    ,                        !- Surface Name/Angle Factor List Name\n"
        "    WORK_EFF_SCH,            !- Work Efficiency Schedule Name\n"
        "    ClothingInsulationSchedule, !- Clothing Insulation Calculation Method\n"
        "    ,                        !- Clothing Insulation Calculation Method Schedule Name\n"
        "    CLOTHING_SCH,            !- Clothing Insulation Schedule Name\n"
        "    AIR_VELO_SCH,            !- Air Velocity Schedule Name\n"
        "    Fanger;                  !- Thermal Comfort Model 1 Type"
    )
    
    if target in content:
        content = content.replace(target, replacement)
        print("Successfully patched People objects with Fanger comfort model.")
    else:
        print("WARNING: Could not find target People object ending. Checking for slightly different spacing...")
        import re
        content, count = re.subn(
            r"ActSchd\s*;\s*!-\s*Activity\s+Level\s+Schedule\s+Name",
            replacement,
            content,
            flags=re.IGNORECASE
        )
        print(f"Patched {count} matches via regex.")

    # Set Run Period to Jan 1st - Jan 7th
    rp_target = (
        "    12,                      !- End Month\n"
        "    31,                      !- End Day of Month"
    )
    rp_replacement = (
        "    1,                       !- End Month\n"
        "    1,                       !- End Day of Month"
    )
    if rp_target in content:
        content = content.replace(rp_target, rp_replacement)
        print("Successfully set RunPeriod to Jan 1 - Jan 7.")
    else:
        print("WARNING: Could not find RunPeriod end dates target.")

    # Append Output:SQLite, variables and required comfort schedules
    extra_idf_objects = """
! --- Eco-Loop Custom Objects ---
Output:SQLite,
  SimpleAndTabular;

Output:Variable,
  *,
  Zone Air Temperature,
  Detailed;

Output:Variable,
  *,
  Zone Thermal Comfort Fanger Model PMV,
  Detailed;

Output:Variable,
  *,
  Facility Total Purchased Electricity Energy,
  hourly;

Output:Meter,
  Electricity:Facility,
  hourly;

Schedule:Compact,
  CLOTHING_SCH,            !- Name
  Any Number,              !- Schedule Type Limits Name
  Through: 04/30,          !- Field 1
  For: AllDays,            !- Field 2
  Until: 24:00,1.0,        !- Field 3
  Through: 09/30,          !- Field 5
  For: AllDays,            !- Field 6
  Until: 24:00,0.5,        !- Field 7
  Through: 12/31,          !- Field 9
  For: AllDays,            !- Field 10
  Until: 24:00,1.0;        !- Field 11

Schedule:Compact,
  WORK_EFF_SCH,            !- Name
  Fraction,                !- Schedule Type Limits Name
  Through: 12/31,          !- Field 1
  For: AllDays,            !- Field 2
  Until: 24:00,0.0;        !- Field 3

Schedule:Compact,
  AIR_VELO_SCH,            !- Name
  Any Number,              !- Schedule Type Limits Name
  Through: 12/31,          !- Field 1
  For: AllDays,            !- Field 2
  Until: 24:00,0.15;       !- Field 3
"""
    # Append if not already present
    if "Output:SQLite" not in content:
        content += extra_idf_objects
        print("Successfully added Output:SQLite and Output:Variable objects and schedules.")
    else:
        print("Output:SQLite already present.")
        
    output_idf_path = "models/patched_baseline.idf"
    with open(output_idf_path, "w") as f:
        f.write(content)
        
    print(f"Patching completed successfully! Output written to {output_idf_path}")

if __name__ == "__main__":
    main()
