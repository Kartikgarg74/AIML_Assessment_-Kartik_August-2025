import pandas as pd
import glob
import os
import json
from collections import Counter
import matplotlib.pyplot as plt
import seaborn as sns

def inspect_all_csvs_comprehensive(folder_path='data'):
    """
    Comprehensive CSV inspection for multi-agent marketing system development
    """
    csv_files = glob.glob(os.path.join(folder_path, '*.csv'))

    if not csv_files:
        print("No CSV files found in the directory.")
        return

    print('=' * 80)
    print('COMPREHENSIVE DATASET ANALYSIS FOR MULTI-AGENT MARKETING SYSTEM')
    print('=' * 80)

    dataset_summary = {}

    for file in sorted(csv_files):
        filename = os.path.basename(file)
        print(f'\n📊 FILE: {filename}')
        print('-' * 70)

        try:
            df = pd.read_csv(file)
            dataset_summary[filename] = {}

            # Basic info
            print(f'Shape: {df.shape[0]:,} rows × {df.shape[1]} columns')
            dataset_summary[filename]['shape'] = df.shape

            # Column analysis
            print('\nColumn Analysis:')
            print(f"{'Column':<25} | {'Type':<12} | {'Missing':<8} | {'Unique':<8} | Sample Values")
            print('-' * 80)

            column_info = []
            for col in df.columns:
                dtype = str(df[col].dtype)
                missing_count = df[col].isnull().sum()
                missing_pct = (missing_count / len(df)) * 100
                unique_count = df[col].nunique()
                samples = list(df[col].dropna().unique()[:3])

                column_info.append({
                    'column': col,
                    'dtype': dtype,
                    'missing_count': missing_count,
                    'missing_pct': missing_pct,
                    'unique_count': unique_count,
                    'samples': samples
                })

                print(f"{col:<25} | {dtype:<12} | {missing_count:>3}({missing_pct:>4.1f}%) | {unique_count:>6} | {samples}")

            dataset_summary[filename]['columns'] = column_info

            # Date columns analysis (important for time-series data)
            date_columns = [col for col in df.columns if 'date' in col.lower() or 'timestamp' in col.lower() or col.endswith('_at')]
            if date_columns:
                print(f'\n📅 Date Range Analysis:')
                for date_col in date_columns:
                    try:
                        df[date_col] = pd.to_datetime(df[date_col])
                        min_date = df[date_col].min()
                        max_date = df[date_col].max()
                        print(f"  {date_col}: {min_date} to {max_date}")
                    except:
                        print(f"  {date_col}: Could not parse as datetime")

            # Numerical columns analysis
            numeric_cols = df.select_dtypes(include=['int64', 'float64']).columns
            if len(numeric_cols) > 0:
                print(f'\n📈 Numerical Statistics:')
                print(df[numeric_cols].describe().round(2))

            # JSON columns analysis (important for configuration data)
            json_columns = [col for col in df.columns if 'json' in col.lower() or col in ['channel_mix', 'target_personas', 'rules_json']]
            if json_columns:
                print(f'\n🔧 JSON Structure Analysis:')
                for json_col in json_columns:
                    try:
                        sample_json = df[json_col].dropna().iloc[0]
                        if isinstance(sample_json, str):
                            parsed = json.loads(sample_json)
                            print(f"  {json_col}: {type(parsed).__name__} - {str(parsed)[:100]}...")
                    except:
                        print(f"  {json_col}: Could not parse JSON structure")

            # Key relationships (important for agent handoffs)
            foreign_keys = [col for col in df.columns if col.endswith('_id') and col != filename.replace('.csv', '_id')]
            if foreign_keys:
                print(f'\n🔗 Foreign Key Relationships:')
                for fk in foreign_keys:
                    fk_unique = df[fk].nunique()
                    print(f"  {fk}: {fk_unique} unique values")

            # Sample data preview
            print('\n📋 Sample Data (First 3 rows):')
            print(df.head(3).to_string())

        except Exception as e:
            print(f'❌ Error reading {filename}: {str(e)}')
            dataset_summary[filename] = {'error': str(e)}

        print('\n' + '=' * 80)

    # Cross-dataset relationship analysis
    print('\n🔄 CROSS-DATASET RELATIONSHIP ANALYSIS')
    print('-' * 50)

    # Find common ID patterns
    all_id_columns = []
    for filename, info in dataset_summary.items():
        if 'columns' in info:
            for col_info in info['columns']:
                if col_info['column'].endswith('_id'):
                    all_id_columns.append((filename, col_info['column']))

    id_counter = Counter([id_col for _, id_col in all_id_columns])
    print("Common ID patterns across datasets:")
    for id_col, count in id_counter.most_common():
        files = [filename for filename, col in all_id_columns if col == id_col]
        print(f"  {id_col}: appears in {count} files - {files}")

    return dataset_summary

def generate_agent_data_mapping(dataset_summary):
    """
    Generate data mapping for each agent based on dataset analysis
    """
    print('\n🤖 AGENT DATA SOURCE MAPPING')
    print('-' * 50)

    agent_mappings = {
        'Lead Triage Agent': {
            'primary': ['leads.csv', 'segments.csv', 'conversations.csv'],
            'secondary': ['memory_short_term.csv', 'memory_long_term.csv'],
            'purpose': 'Lead scoring, segmentation, and triage classification'
        },
        'Engagement Agent': {
            'primary': ['interactions.csv', 'ab_variants.csv', 'campaigns.csv'],
            'secondary': ['memory_episodic.csv', 'conversions.csv'],
            'purpose': 'Personalized outreach and channel optimization'
        },
        'Campaign Optimization Agent': {
            'primary': ['campaign_daily.csv', 'conversions.csv', 'ab_variants.csv'],
            'secondary': ['campaigns.csv', 'semantic_kg_triples.csv'],
            'purpose': 'Performance monitoring and strategy adaptation'
        }
    }

    for agent, mapping in agent_mappings.items():
        print(f"\n{agent}:")
        print(f"  Purpose: {mapping['purpose']}")
        print(f"  Primary Data Sources: {', '.join(mapping['primary'])}")
        print(f"  Secondary Data Sources: {', '.join(mapping['secondary'])}")

    return agent_mappings

def analyze_memory_architecture(dataset_summary):
    """
    Analyze memory-related datasets for adaptive learning architecture
    """
    print('\n🧠 ADAPTIVE MEMORY ARCHITECTURE ANALYSIS')
    print('-' * 50)

    memory_files = {
        'memory_short_term.csv': 'Active conversation context (TTL-based)',
        'memory_long_term.csv': 'Customer preferences and RFM scoring',
        'memory_episodic.csv': 'Successful strategy patterns',
        'semantic_kg_triples.csv': 'Domain knowledge relationships'
    }

    for memory_file, description in memory_files.items():
        print(f"\n{memory_file}: {description}")
        if memory_file in dataset_summary and 'columns' in dataset_summary[memory_file]:
            cols = [col['column'] for col in dataset_summary[memory_file]['columns']]
            print(f"  Key columns: {', '.join(cols)}")

# Run comprehensive analysis
if __name__ == "__main__":
    dataset_summary = inspect_all_csvs_comprehensive()
    agent_mappings = generate_agent_data_mapping(dataset_summary)
    analyze_memory_architecture(dataset_summary)
