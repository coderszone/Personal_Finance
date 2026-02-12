import csv
import os
import sys

def main():

    if len(sys.argv) != 2:
        print("Usage:")
        print("  python convert_csv_to_uppercase.py <relative_or_absolute_csv_path>")
        sys.exit(1)

    csv_file = sys.argv[1]

    # Resolve relative path from where command is run
    csv_file = os.path.abspath(csv_file)

    if not os.path.exists(csv_file):
        print(f"Error: File not found: {csv_file}")
        sys.exit(1)

    temp_file = csv_file + ".tmp"

    with open(csv_file, "r", newline="", encoding="utf-8") as infile, \
         open(temp_file, "w", newline="", encoding="utf-8") as outfile:

        reader = csv.reader(infile)
        writer = csv.writer(outfile)

        for row in reader:
            upper_row = [
                cell.upper() if isinstance(cell, str) else cell
                for cell in row
            ]
            writer.writerow(upper_row)

    # Replace original file safely
    os.replace(temp_file, csv_file)

    print("Success! Converted to uppercase:")
    print(csv_file)


if __name__ == "__main__":
    main()
