import os

routes_path = os.path.abspath(r"backend\app\api\routes.py")

with open(routes_path, "r", encoding="utf-8") as f:
    lines = f.readlines()

# Find start and end of field health block
# Start: def _serialize_analysis_record
# End: end of get_field_threshold_config()
start_fh_idx = None
end_fh_idx = None

for i, line in enumerate(lines):
    if line.startswith("def _serialize_analysis_record"):
        start_fh_idx = i
    if line.startswith("async def get_field_threshold_config"):
        # find the end of this function (up to the next @router.get or comment)
        for j in range(i + 1, len(lines)):
            if lines[j].startswith("@router.get(\n") or lines[j].startswith("@router.get("):
                end_fh_idx = j
                break

print(f"Field health block lines: {start_fh_idx} to {end_fh_idx}")
fh_block = lines[start_fh_idx:end_fh_idx]

# Remove the block from its current location
remaining_lines = lines[:start_fh_idx] + lines[end_fh_idx:]

# Find insertion point: right before @router.get("\n    \"/fields/{field_id}\"
insert_idx = None
for i, line in enumerate(remaining_lines):
    if "/fields/{field_id}" in line and i > 0 and remaining_lines[i-1].startswith("@router.get"):
        insert_idx = i - 1
        break

print(f"Insertion index before /fields/{{field_id}}: {insert_idx}")
new_lines = remaining_lines[:insert_idx] + fh_block + ["\n"] + remaining_lines[insert_idx:]

with open(routes_path, "w", encoding="utf-8") as f:
    f.writelines(new_lines)

print("Reordered routes.py successfully.")
