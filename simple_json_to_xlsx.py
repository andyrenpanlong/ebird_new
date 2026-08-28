#!/usr/bin/env python3
"""
Simple converter for bird_multilingual_*.json files to Excel
Creates a clean, organized Excel file with multiple sheets
"""

import json
import pandas as pd
import glob
import os

def convert_json_to_xlsx(pattern="bird_multilingual_*.json", output_file="bird_data.xlsx"):
    """
    Convert JSON files matching pattern to Excel with multiple sheets
    
    Args:
        pattern: File pattern to match (default: bird_multilingual_*.json)
        output_file: Output Excel file name
    """
    
    # Find all matching JSON files (exclude progress files)
    files = [f for f in glob.glob(pattern) if '.progress.' not in f]
    
    if not files:
        print(f"No files found matching pattern: {pattern}")
        return
    
    print(f"Found {len(files)} files to convert:")
    for f in files:
        print(f"  - {f}")
    
    # Load all JSON files
    all_data = {}
    
    for file_path in files:
        # Extract language code from filename
        lang_code = os.path.basename(file_path).replace('bird_multilingual_', '').replace('.json', '')
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
                if isinstance(data, list) and len(data) > 0:
                    all_data[lang_code] = data
                    print(f"✅ Loaded {lang_code}: {len(data)} records")
                else:
                    print(f"❌ Invalid data format in {file_path}")
        except Exception as e:
            print(f"❌ Error loading {file_path}: {e}")
    
    if not all_data:
        print("No valid data loaded!")
        return
    
    # Create Excel file with multiple sheets
    with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
        
        # Create individual language sheets
        for lang_code, data in all_data.items():
            df = pd.DataFrame(data)
            sheet_name = f"birds_{lang_code}"
            df.to_excel(writer, sheet_name=sheet_name, index=False)
            print(f"Created sheet: {sheet_name}")
        
        # Create combined sheet with all common names
        if len(all_data) > 1:
            combined_data = create_combined_sheet(all_data)
            if combined_data is not None:
                combined_data.to_excel(writer, sheet_name='all_languages_combined', index=False)
                print(f"Created combined sheet with {len(combined_data)} records")
        
        # Create summary sheet
        summary_data = []
        for lang_code, data in all_data.items():
            df = pd.DataFrame(data)
            summary_data.append({
                'Language': lang_code,
                'Records': len(data),
                'Columns': len(df.columns),
                'Column Names': ', '.join(df.columns.tolist()[:5]) + ('...' if len(df.columns) > 5 else '')
            })
        
        summary_df = pd.DataFrame(summary_data)
        summary_df.to_excel(writer, sheet_name='summary', index=False)
        print("Created summary sheet")
    
    print(f"\n🎉 Successfully created: {output_file}")

def create_combined_sheet(all_data):
    """Create a combined sheet with data from all languages"""
    
    # Use the first language as base
    base_lang = list(all_data.keys())[0]
    base_data = all_data[base_lang]
    
    combined_records = []
    
    for base_record in base_data:
        if not isinstance(base_record, dict):
            continue
            
        # Start with base record
        combined_record = base_record.copy()
        
        # Add common names from other languages
        species_code = base_record.get('species_code')
        if species_code:
            for lang_code, lang_data in all_data.items():
                if lang_code == base_lang:
                    continue
                
                # Find matching record in this language
                matching_record = next(
                    (record for record in lang_data 
                     if isinstance(record, dict) and record.get('species_code') == species_code), 
                    None
                )
                
                if matching_record:
                    # Find the common name field
                    for key, value in matching_record.items():
                        if key.startswith('common_name_'):
                            combined_record[f'common_name_{lang_code}'] = value
                            break
        
        combined_records.append(combined_record)
    
    return pd.DataFrame(combined_records) if combined_records else None

if __name__ == "__main__":
    # Convert all bird_multilingual_*.json files
    convert_json_to_xlsx()