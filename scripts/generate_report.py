#!/usr/bin/env python3
"""
Generate HTML report from comparison results
"""

import json
import argparse
from pathlib import Path
import datetime


HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
    <title>Robot Simulation vs Reality Report</title>
    <style>
        body { font-family: Arial, sans-serif; margin: 40px; background-color: #f5f5f5; }
        .container { max-width: 1200px; margin: 0 auto; background: white; padding: 30px; border-radius: 8px; box-shadow: 0 2px 10px rgba(0,0,0,0.1); }
        h1, h2 { color: #333; border-bottom: 2px solid #007acc; padding-bottom: 10px; }
        h3 { color: #555; margin-top: 25px; }
        .score { font-size: 2em; font-weight: bold; text-align: center; margin: 20px 0; }
        .excellent { color: #28a745; }
        .good { color: #17a2b8; }
        .fair { color: #ffc107; }
        .poor { color: #dc3545; }
        table { width: 100%; border-collapse: collapse; margin: 15px 0; }
        th, td { border: 1px solid #ddd; padding: 12px; text-align: left; }
        th { background-color: #f8f9fa; font-weight: bold; }
        .severity-high { background-color: #f8d7da; color: #721c24; }
        .severity-medium { background-color: #fff3cd; color: #856404; }
        .severity-low { background-color: #d1ecf1; color: #0c5460; }
        .recommendation { background: #e7f3ff; padding: 15px; border-left: 4px solid #007acc; margin: 10px 0; }
        .stat-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 15px; margin: 20px 0; }
        .stat-card { background: #f8f9fa; padding: 15px; border-radius: 5px; text-align: center; }
        .stat-number { font-size: 1.5em; font-weight: bold; color: #007acc; }
        .progress-bar { background: #e9ecef; height: 20px; border-radius: 10px; overflow: hidden; margin: 5px 0; }
        .progress-fill { background: #007acc; height: 100%; transition: width 0.3s ease; }
        ul { padding-left: 20px; }
        li { margin: 5px 0; }
        .footer { margin-top: 40px; text-align: center; color: #666; font-size: 0.9em; }
    </style>
</head>
<body>
    <div class="container">
        <h1>🤖 Robot Simulation vs Reality Comparison Report</h1>
        
        <div class="score {score_class}">
            Overall Similarity: {overall_score}% ({grade})
        </div>
        
        <h2>📊 Performance Breakdown</h2>
        <div class="stat-grid">
            {score_cards}
        </div>
        
        <h2>📈 System Statistics</h2>
        <table>
            <tr>
                <th>Category</th>
                <th>Simulation</th>
                <th>Reality</th>
                <th>Common</th>
                <th>Match Rate</th>
            </tr>
            {stats_rows}
        </table>
        
        <h2>⚠️ Critical Issues ({high_count})</h2>
        {critical_issues}
        
        <h2>🔧 Medium Priority Issues ({medium_count})</h2>
        {medium_issues}
        
        <h2>📋 Recommendations</h2>
        {recommendations}
        
        <h2>📊 Detailed Analysis</h2>
        
        <h3>Topics Analysis</h3>
        <div class="stat-grid">
            <div class="stat-card">
                <div class="stat-number">{topic_total_sim}</div>
                <div>Simulation Topics</div>
            </div>
            <div class="stat-card">
                <div class="stat-number">{topic_total_real}</div>
                <div>Reality Topics</div>
            </div>
            <div class="stat-card">
                <div class="stat-number">{topic_common}</div>
                <div>Common Topics</div>
            </div>
            <div class="stat-card">
                <div class="stat-number">{topic_match_rate}%</div>
                <div>Match Rate</div>
            </div>
        </div>
        
        {missing_topics}
        
        <h3>Frequency Analysis</h3>
        {frequency_table}
        
        <h3>Transform Differences</h3>
        {transform_table}
        
        <div class="footer">
            Report generated on {timestamp}<br>
            <em>Helhest Robot Debug Package v1.0</em>
        </div>
    </div>
</body>
</html>
"""


def generate_html_report(results_file: Path, output_file: Path):
    """Generate HTML report from JSON results"""
    
    with open(results_file, 'r') as f:
        data = json.load(f)
    
    # Calculate score class and grade
    score = data['similarity_scores']['overall']
    if score > 90:
        score_class, grade = 'excellent', 'EXCELLENT'
    elif score > 75:
        score_class, grade = 'good', 'GOOD'
    elif score > 60:
        score_class, grade = 'fair', 'FAIR'
    else:
        score_class, grade = 'poor', 'POOR'
    
    # Generate score cards
    score_cards = ""
    for category, cat_score in data['similarity_scores']['breakdown'].items():
        progress_width = min(100, max(0, cat_score))
        score_cards += f"""
        <div class="stat-card">
            <div class="stat-number">{cat_score:.1f}%</div>
            <div>{category}</div>
            <div class="progress-bar">
                <div class="progress-fill" style="width: {progress_width}%"></div>
            </div>
        </div>
        """
    
    # Generate statistics rows
    stats_rows = ""
    
    # Topics row
    topic_summary = data.get('topics', {}).get('summary', {})
    stats_rows += f"""
    <tr>
        <td>Topics</td>
        <td>{topic_summary.get('total_sim', 0)}</td>
        <td>{topic_summary.get('total_real', 0)}</td>
        <td>{topic_summary.get('common', 0)}</td>
        <td>{topic_summary.get('match_percentage', 0):.1f}%</td>
    </tr>
    """
    
    # Nodes row
    node_summary = data.get('nodes', {}).get('summary', {})
    node_total_sim = node_summary.get('total_sim', 0)
    node_total_real = node_summary.get('total_real', 0)
    node_common = node_summary.get('common', 0)
    node_match_rate = (node_common / max(node_total_sim, node_total_real) * 100) if max(node_total_sim, node_total_real) > 0 else 0
    
    stats_rows += f"""
    <tr>
        <td>Nodes</td>
        <td>{node_total_sim}</td>
        <td>{node_total_real}</td>
        <td>{node_common}</td>
        <td>{node_match_rate:.1f}%</td>
    </tr>
    """
    
    # TF Frames row
    tf_summary = data.get('tf_tree', {}).get('summary', {})
    tf_total_sim = tf_summary.get('total_sim_frames', 0)
    tf_total_real = tf_summary.get('total_real_frames', 0)
    tf_common = tf_summary.get('common_frames', 0)
    tf_match_rate = (tf_common / max(tf_total_sim, tf_total_real) * 100) if max(tf_total_sim, tf_total_real) > 0 else 0
    
    stats_rows += f"""
    <tr>
        <td>TF Frames</td>
        <td>{tf_total_sim}</td>
        <td>{tf_total_real}</td>
        <td>{tf_common}</td>
        <td>{tf_match_rate:.1f}%</td>
    </tr>
    """
    
    # Generate issues lists
    discrepancies = data.get('discrepancies', [])
    high_issues = [d for d in discrepancies if d['severity'] == 'HIGH']
    medium_issues = [d for d in discrepancies if d['severity'] == 'MEDIUM']
    
    critical_issues = ""
    if high_issues:
        critical_issues = "<ul>"
        for issue in high_issues[:10]:
            critical_issues += f'<li class="severity-high"><strong>{issue["category"].upper()}:</strong> {issue["message"]}</li>'
        critical_issues += "</ul>"
    else:
        critical_issues = "<p>✅ No critical issues found!</p>"
    
    medium_issues_html = ""
    if medium_issues:
        medium_issues_html = "<ul>"
        for issue in medium_issues[:10]:
            medium_issues_html += f'<li class="severity-medium"><strong>{issue["category"].upper()}:</strong> {issue["message"]}</li>'
        medium_issues_html += "</ul>"
    else:
        medium_issues_html = "<p>✅ No medium priority issues found!</p>"
    
    # Generate recommendations
    recommendations_html = ""
    for rec in data.get('recommendations', [])[:5]:
        recommendations_html += f"""
        <div class="recommendation">
            <strong>{rec['category']} ({rec['priority']} Priority)</strong><br>
            {rec['recommendation']}
        </div>
        """
    
    # Missing topics
    missing_topics = ""
    only_in_real = data.get('topics', {}).get('only_in_reality', [])
    if only_in_real:
        missing_topics = f"""
        <h4>Topics Missing in Simulation ({len(only_in_real)})</h4>
        <ul>
        """ + "".join(f"<li>{topic}</li>" for topic in only_in_real[:10]) + "</ul>"
    
    # Frequency analysis table
    frequency_table = ""
    frequencies = data.get('frequencies', {})
    if frequencies:
        frequency_table = """
        <table>
            <tr>
                <th>Topic</th>
                <th>Simulation (Hz)</th>
                <th>Reality (Hz)</th>
                <th>Difference (%)</th>
                <th>Status</th>
            </tr>
        """
        for topic, freq_data in list(frequencies.items())[:15]:
            status = "✅ Match" if freq_data.get('match', True) else "❌ Mismatch"
            frequency_table += f"""
            <tr>
                <td>{topic}</td>
                <td>{freq_data.get('sim_hz', 0):.1f}</td>
                <td>{freq_data.get('real_hz', 0):.1f}</td>
                <td>{freq_data.get('difference_percent', 0):.1f}</td>
                <td>{status}</td>
            </tr>
            """
        frequency_table += "</table>"
    
    # Transform differences table
    transform_table = ""
    tf_diffs = data.get('tf_tree', {}).get('transform_differences', [])
    if tf_diffs:
        transform_table = """
        <table>
            <tr>
                <th>Frame</th>
                <th>Translation Error (m)</th>
                <th>Simulation Position</th>
                <th>Reality Position</th>
            </tr>
        """
        for diff in tf_diffs[:10]:
            sim_trans = diff.get('sim_translation', {})
            real_trans = diff.get('real_translation', {})
            sim_pos = f"({sim_trans.get('x', 0):.3f}, {sim_trans.get('y', 0):.3f}, {sim_trans.get('z', 0):.3f})"
            real_pos = f"({real_trans.get('x', 0):.3f}, {real_trans.get('y', 0):.3f}, {real_trans.get('z', 0):.3f})"
            
            transform_table += f"""
            <tr>
                <td>{diff['frame']}</td>
                <td>{diff['translation_error_m']:.4f}</td>
                <td>{sim_pos}</td>
                <td>{real_pos}</td>
            </tr>
            """
        transform_table += "</table>"
    else:
        transform_table = "<p>✅ No significant transform differences found!</p>"
    
    # Fill template
    html_content = HTML_TEMPLATE.format(
        overall_score=score,
        grade=grade,
        score_class=score_class,
        score_cards=score_cards,
        stats_rows=stats_rows,
        high_count=len(high_issues),
        medium_count=len(medium_issues),
        critical_issues=critical_issues,
        medium_issues=medium_issues_html,
        recommendations=recommendations_html or "<p>No specific recommendations generated.</p>",
        topic_total_sim=topic_summary.get('total_sim', 0),
        topic_total_real=topic_summary.get('total_real', 0),
        topic_common=topic_summary.get('common', 0),
        topic_match_rate=topic_summary.get('match_percentage', 0),
        missing_topics=missing_topics,
        frequency_table=frequency_table or "<p>No frequency data available.</p>",
        transform_table=transform_table,
        timestamp=datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    )
    
    # Write HTML file
    with open(output_file, 'w') as f:
        f.write(html_content)
    
    print(f"HTML report generated: {output_file}")


def main():
    parser = argparse.ArgumentParser(description='Generate HTML report from comparison results')
    parser.add_argument('results_file', type=str,
                       help='Path to comparison_results.json file')
    parser.add_argument('--output', '-o', type=str,
                       help='Output HTML file path')
    
    args = parser.parse_args()
    
    results_file = Path(args.results_file)
    if not results_file.exists():
        print(f"Error: Results file not found: {results_file}")
        return 1
    
    if args.output:
        output_file = Path(args.output)
    else:
        output_file = results_file.parent / 'comparison_report.html'
    
    try:
        generate_html_report(results_file, output_file)
        return 0
    except Exception as e:
        print(f"Error generating report: {e}")
        return 1


if __name__ == '__main__':
    exit(main())