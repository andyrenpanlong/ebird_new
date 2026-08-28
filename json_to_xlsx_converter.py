#!/usr/bin/env python3
"""
Convert bird_multilingual_*.json files to Excel format
Reorganizes data by fields and creates separate sheets for different languages
Includes data deduplication and quality checks
"""

import json
import pandas as pd
import glob
import os
from pathlib import Path
from collections import defaultdict

def deduplicate_data(data, lang_code):
    """Remove duplicate records based on species_code"""
    if not data:
        return data
    
    seen_codes = set()
    deduplicated = []
    duplicates_count = 0
    
    for item in data:
        if not isinstance(item, dict):
            continue
            
        species_code = item.get('species_code')
        if not species_code:
            continue
            
        if species_code in seen_codes:
            duplicates_count += 1
            continue
            
        seen_codes.add(species_code)
        deduplicated.append(item)
    
    if duplicates_count > 0:
        print(f"  🔄 Removed {duplicates_count} duplicate records")
    
    return deduplicated

def validate_data_quality(data, lang_code):
    """Validate data quality and report issues"""
    if not data:
        return data
    
    issues = {
        'missing_species_code': 0,
        'missing_scientific_name': 0,
        'missing_common_name': 0,
        'empty_description': 0
    }
    
    valid_records = []
    
    for item in data:
        if not isinstance(item, dict):
            continue
            
        # Check for missing species_code
        if not item.get('species_code'):
            issues['missing_species_code'] += 1
            continue  # Skip records without species_code
            
        # Check for missing scientific_name
        if not item.get('scientific_name'):
            issues['missing_scientific_name'] += 1
            
        # Check for missing common name
        common_name_key = f'common_name_{lang_code}'
        if not item.get(common_name_key):
            issues['missing_common_name'] += 1
            
        # Check for empty description
        if not item.get('description_en'):
            issues['empty_description'] += 1
            
        valid_records.append(item)
    
    # Report issues
    total_issues = sum(issues.values())
    if total_issues > 0:
        print(f"  ⚠️  Data quality issues found:")
        for issue_type, count in issues.items():
            if count > 0:
                print(f"     - {issue_type.replace('_', ' ').title()}: {count}")
    
    return valid_records

def load_json_files(pattern="bird_multilingual_*.json"):
    """Load all JSON files matching the pattern with deduplication and validation"""
    files = glob.glob(pattern)
    data = {}
    
    for file_path in files:
        # Skip progress files
        if '.progress.' in file_path:
            print(f"Skipping progress file: {file_path}")
            continue
            
        # Extract language code from filename
        filename = Path(file_path).stem
        lang_code = filename.split('_')[-1]  # Get the last part after underscore
        
        print(f"Loading {file_path} (language: {lang_code})")
        
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                json_data = json.load(f)
                
                # Validate that it's a list of dictionaries
                if isinstance(json_data, list) and len(json_data) > 0:
                    if isinstance(json_data[0], dict):
                        print(f"  📦 Raw data: {len(json_data)} records")
                        
                        # Deduplicate data
                        deduplicated_data = deduplicate_data(json_data, lang_code)
                        
                        # Validate data quality
                        validated_data = validate_data_quality(deduplicated_data, lang_code)
                        
                        data[lang_code] = validated_data
                        print(f"  ✅ Final data: {len(validated_data)} records")
                    else:
                        print(f"  ❌ Invalid format: first item is not a dictionary")
                else:
                    print(f"  ❌ Invalid format: not a list or empty")
                    
        except Exception as e:
            print(f"  ❌ Error loading {file_path}: {e}")
            continue
    
    return data

def get_all_unique_species(data):
    """Get all unique species codes from all languages"""
    all_species = set()
    
    for lang_code, lang_data in data.items():
        for item in lang_data:
            if isinstance(item, dict) and item.get('species_code'):
                all_species.add(item['species_code'])
    
    return sorted(list(all_species))

def create_species_lookup(data):
    """Create a lookup dictionary for fast species data retrieval"""
    lookup = defaultdict(dict)
    
    for lang_code, lang_data in data.items():
        for item in lang_data:
            if isinstance(item, dict) and item.get('species_code'):
                species_code = item['species_code']
                lookup[species_code][lang_code] = item
    
    return lookup

def create_combined_dataframe(data):
    """Create a combined DataFrame with all languages, ensuring no duplicates"""
    if not data:
        return None
    
    print("🔄 Creating combined dataset...")
    
    # Get all unique species codes across all languages
    all_species_codes = get_all_unique_species(data)
    print(f"  📊 Found {len(all_species_codes)} unique species across all languages")
    
    # Create species lookup for fast access
    species_lookup = create_species_lookup(data)
    
    # Define common fields
    common_fields = ['species_code', 'scientific_name', 'url', 'family_scientific', 
                    'family_common', 'order', 'conservation_status', 'description_en']
    
    df_data = []
    languages = list(data.keys())
    
    for species_code in all_species_codes:
        row = {'species_code': species_code}
        
        # Find the best source for common fields (prefer languages with more complete data)
        best_source = None
        max_fields = 0
        
        for lang_code in languages:
            if species_code in species_lookup and lang_code in species_lookup[species_code]:
                item = species_lookup[species_code][lang_code]
                field_count = sum(1 for field in common_fields if item.get(field))
                if field_count > max_fields:
                    max_fields = field_count
                    best_source = item
        
        # Fill common fields from best source
        if best_source:
            for field in common_fields[1:]:  # Skip species_code as it's already set
                row[field] = best_source.get(field, '')
        else:
            # Fallback: empty values
            for field in common_fields[1:]:
                row[field] = ''
        
        # Add language-specific common names
        for lang_code in languages:
            common_name_key = f'common_name_{lang_code}'
            
            if (species_code in species_lookup and 
                lang_code in species_lookup[species_code]):
                
                item = species_lookup[species_code][lang_code]
                
                # Try to get the common name
                if common_name_key in item:
                    row[common_name_key] = item[common_name_key]
                else:
                    # Fallback: look for any common_name field
                    found_name = False
                    for key in item.keys():
                        if key.startswith('common_name_'):
                            row[common_name_key] = item[key]
                            found_name = True
                            break
                    if not found_name:
                        row[common_name_key] = ''
            else:
                row[common_name_key] = ''
        
        df_data.append(row)
    
    combined_df = pd.DataFrame(df_data)
    
    # Report statistics
    print(f"  ✅ Combined dataset created with {len(combined_df)} species")
    
    # Count completeness for each language
    for lang_code in languages:
        common_name_key = f'common_name_{lang_code}'
        if common_name_key in combined_df.columns:
            non_empty = combined_df[common_name_key].str.strip().ne('').sum()
            completeness = (non_empty / len(combined_df)) * 100
            print(f"     - {lang_code}: {non_empty}/{len(combined_df)} ({completeness:.1f}%) names")
    
    return combined_df

def create_language_specific_sheets(data):
    """Create separate DataFrames for each language with additional statistics"""
    sheets = {}
    
    print("🔄 Creating language-specific sheets...")
    
    for lang_code, lang_data in data.items():
        df = pd.DataFrame(lang_data)
        
        # Add statistics
        if not df.empty:
            # Count non-empty fields
            stats = {}
            for col in df.columns:
                if col != 'species_code':  # Skip species_code as it should always be present
                    non_empty = df[col].notna() & (df[col].str.strip() != '')
                    stats[f'{col}_completeness'] = non_empty.sum()
            
            print(f"  📊 {lang_code}: {len(df)} records")
            
            # Show key statistics
            if 'scientific_name' in df.columns:
                sci_names = df['scientific_name'].notna() & (df['scientific_name'].str.strip() != '')
                print(f"     - Scientific names: {sci_names.sum()}/{len(df)} ({sci_names.sum()/len(df)*100:.1f}%)")
            
            common_name_col = f'common_name_{lang_code}'
            if common_name_col in df.columns:
                common_names = df[common_name_col].notna() & (df[common_name_col].str.strip() != '')
                print(f"     - Common names: {common_names.sum()}/{len(df)} ({common_names.sum()/len(df)*100:.1f}%)")
            
            if 'description_en' in df.columns:
                descriptions = df['description_en'].notna() & (df['description_en'].str.strip() != '')
                print(f"     - Descriptions: {descriptions.sum()}/{len(df)} ({descriptions.sum()/len(df)*100:.1f}%)")
        
        sheets[f'birds_{lang_code}'] = df
    
    return sheets

def create_data_quality_sheet(combined_df, language_sheets):
    """Create a data quality analysis sheet"""
    if combined_df is None:
        return pd.DataFrame()
    
    quality_data = []
    
    # Overall statistics
    total_species = len(combined_df)
    quality_data.append({
        'Metric': 'Total Unique Species',
        'Value': total_species,
        'Percentage': '100.0%',
        'Description': 'Total number of unique species across all languages'
    })
    
    # Common field completeness
    common_fields = ['scientific_name', 'family_scientific', 'family_common', 
                    'order', 'conservation_status', 'description_en']
    
    for field in common_fields:
        if field in combined_df.columns:
            non_empty = combined_df[field].notna() & (combined_df[field].str.strip() != '')
            count = non_empty.sum()
            percentage = (count / total_species) * 100
            quality_data.append({
                'Metric': f'{field.replace("_", " ").title()} Completeness',
                'Value': f'{count}/{total_species}',
                'Percentage': f'{percentage:.1f}%',
                'Description': f'Records with non-empty {field.replace("_", " ")}'
            })
    
    # Language-specific completeness
    for sheet_name, df in language_sheets.items():
        lang_code = sheet_name.split('_')[-1]
        common_name_col = f'common_name_{lang_code}'
        
        if common_name_col in combined_df.columns:
            non_empty = combined_df[common_name_col].notna() & (combined_df[common_name_col].str.strip() != '')
            count = non_empty.sum()
            percentage = (count / total_species) * 100
            quality_data.append({
                'Metric': f'{lang_code.upper()} Common Names',
                'Value': f'{count}/{total_species}',
                'Percentage': f'{percentage:.1f}%',
                'Description': f'Species with {lang_code} common names'
            })
    
    return pd.DataFrame(quality_data)

def save_to_excel(combined_df, language_sheets, output_file="bird_multilingual_data.xlsx"):
    """Save all data to Excel with multiple sheets including quality analysis"""
    
    print(f"💾 Saving to Excel: {output_file}")
    
    with pd.ExcelWriter(output_file, engine='openpyxl') as writer:
        # Write combined data to main sheet
        if combined_df is not None:
            combined_df.to_excel(writer, sheet_name='combined_all_languages', index=False)
            print(f"  ✅ Combined sheet: {len(combined_df)} records")
        
        # Write language-specific sheets
        for sheet_name, df in language_sheets.items():
            # Limit sheet name length for Excel compatibility
            safe_sheet_name = sheet_name[:31] if len(sheet_name) > 31 else sheet_name
            df.to_excel(writer, sheet_name=safe_sheet_name, index=False)
            print(f"  ✅ {safe_sheet_name}: {len(df)} records")
        
        # Create data quality sheet
        quality_df = create_data_quality_sheet(combined_df, language_sheets)
        if not quality_df.empty:
            quality_df.to_excel(writer, sheet_name='data_quality', index=False)
            print(f"  ✅ Data quality sheet created")
        
        # Create a summary sheet
        summary_data = []
        if combined_df is not None:
            summary_data.append({
                'Sheet Name': 'combined_all_languages',
                'Description': 'All languages combined with deduplication',
                'Record Count': len(combined_df),
                'Unique Species': len(combined_df),
                'Languages': len([col for col in combined_df.columns if col.startswith('common_name_')]),
                'Data Quality': 'Deduplicated and validated'
            })
        
        for sheet_name, df in language_sheets.items():
            lang_code = sheet_name.split('_')[-1]
            safe_sheet_name = sheet_name[:31] if len(sheet_name) > 31 else sheet_name
            summary_data.append({
                'Sheet Name': safe_sheet_name,
                'Description': f'Original {lang_code} language data',
                'Record Count': len(df),
                'Unique Species': len(df['species_code'].unique()) if 'species_code' in df.columns else 'N/A',
                'Languages': 1,
                'Data Quality': 'Deduplicated and validated'
            })
        
        summary_df = pd.DataFrame(summary_data)
        summary_df.to_excel(writer, sheet_name='summary', index=False)
        print(f"  ✅ Summary sheet created")

def main():
    """Main function to convert JSON files to Excel with deduplication and quality checks"""
    print("=== JSON to Excel Converter with Deduplication ===\n")
    
    # Load all JSON files with deduplication and validation
    print("📂 Loading and processing JSON files...")
    data = load_json_files()
    
    if not data:
        print("❌ No JSON files found matching pattern 'bird_multilingual_*.json'")
        return
    
    print(f"\n📊 Processing summary:")
    print(f"   Languages loaded: {len(data)}")
    print(f"   Language codes: {', '.join(sorted(data.keys()))}")
    
    # Show per-language statistics
    total_records = 0
    for lang_code, lang_data in data.items():
        total_records += len(lang_data)
        print(f"   {lang_code}: {len(lang_data)} records")
    
    print(f"   Total records: {total_records}")
    
    # Create combined DataFrame with deduplication
    print(f"\n🔄 Creating combined dataset...")
    combined_df = create_combined_dataframe(data)
    
    # Create language-specific sheets
    print(f"\n📋 Creating language-specific sheets...")
    language_sheets = create_language_specific_sheets(data)
    
    # Save to Excel
    output_file = "bird_multilingual_data_deduplicated.xlsx"
    print(f"\n💾 Saving to Excel...")
    save_to_excel(combined_df, language_sheets, output_file)
    
    print(f"\n🎉 Conversion completed successfully!")
    print(f"📁 Output file: {output_file}")
    
    # Print final summary
    if combined_df is not None:
        print(f"\n📈 Final Statistics:")
        print(f"   📊 Combined dataset: {len(combined_df)} unique species")
        print(f"   🌍 Languages: {len([col for col in combined_df.columns if col.startswith('common_name_')])}")
        print(f"   📋 Total columns: {len(combined_df.columns)}")
        
        # Show data completeness
        print(f"\n📋 Data Completeness:")
        for lang_code in sorted(data.keys()):
            common_name_col = f'common_name_{lang_code}'
            if common_name_col in combined_df.columns:
                non_empty = combined_df[common_name_col].notna() & (combined_df[common_name_col].str.strip() != '')
                completeness = (non_empty.sum() / len(combined_df)) * 100
                print(f"   {lang_code}: {non_empty.sum()}/{len(combined_df)} ({completeness:.1f}%)")
        
        # Show common field completeness
        common_fields = ['scientific_name', 'description_en', 'conservation_status']
        for field in common_fields:
            if field in combined_df.columns:
                non_empty = combined_df[field].notna() & (combined_df[field].str.strip() != '')
                completeness = (non_empty.sum() / len(combined_df)) * 100
                print(f"   {field}: {non_empty.sum()}/{len(combined_df)} ({completeness:.1f}%)")
    
    print(f"\n✨ Features included:")
    print(f"   ✅ Automatic deduplication by species_code")
    print(f"   ✅ Data quality validation and reporting")
    print(f"   ✅ Combined dataset with all languages")
    print(f"   ✅ Individual language sheets")
    print(f"   ✅ Data quality analysis sheet")
    print(f"   ✅ Comprehensive summary sheet")

if __name__ == "__main__":
    main()