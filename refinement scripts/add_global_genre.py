#!/usr/bin/env python3
"""
Script to add "Global" genre to movies not made in USA or UK.

This script processes a JSON file containing movie data and adds the "Global" 
genre to any film whose Countries list does not include "USA" or "UK".

Usage:
    python add_global_genre.py <input_json_file> <output_json_file>

Example:
    python add_global_genre.py input/movies.json output/movies_with_global.json
"""

import json
import sys
from pathlib import Path


def is_usa_or_uk_film(countries):
    """
    Check if a film is from USA or UK.
    
    Args:
        countries: List of country strings
        
    Returns:
        bool: True if USA or UK is in the countries list, False otherwise
    """
    if not countries or not isinstance(countries, list):
        return False
    
    # Normalize country strings for comparison (handle variations in spacing/case)
    normalized_countries = [country.strip().upper() for country in countries]
    
    return any('USA' in country or 'UK' in country or 'UNITED KINGDOM' in country 
               for country in normalized_countries)


def add_global_genre(movie):
    """
    Add "Global" genre to a movie if it's not from USA or UK.
    
    Args:
        movie: Dictionary containing movie data
        
    Returns:
        dict: Modified movie dictionary
    """
    countries = movie.get('Countries', [])
    genres = movie.get('Genres', [])
    
    # Check if movie is not from USA or UK
    if not is_usa_or_uk_film(countries):
        # Add "Global" genre if not already present
        if 'Global' not in genres:
            genres.append('Global')
            movie['Genres'] = genres
    
    return movie


def process_json_file(input_file, output_file):
    """
    Process the JSON file and add Global genre where appropriate.
    
    Args:
        input_file: Path to input JSON file
        output_file: Path to output JSON file
    """
    # Read input file
    print(f"Reading {input_file}...")
    with open(input_file, 'r', encoding='utf-8') as f:
        movies = json.load(f)
    
    if not isinstance(movies, list):
        print("Error: JSON file should contain a list of movies")
        sys.exit(1)
    
    print(f"Processing {len(movies)} movies...")
    
    # Track statistics
    global_added = 0
    usa_uk_films = 0
    
    # Process each movie
    for movie in movies:
        countries = movie.get('Countries', [])
        
        if is_usa_or_uk_film(countries):
            usa_uk_films += 1
        else:
            # Check if we're adding Global genre
            if 'Global' not in movie.get('Genres', []):
                add_global_genre(movie)
                global_added += 1
    
    # Write output file
    print(f"Writing results to {output_file}...")
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(movies, f, indent=2, ensure_ascii=False)
    
    # Print statistics
    print("\n=== Processing Complete ===")
    print(f"Total movies processed: {len(movies)}")
    print(f"USA/UK films: {usa_uk_films}")
    print(f"Global genre added to: {global_added} films")
    print(f"Output saved to: {output_file}")


def main():
    """Main function to handle command line arguments."""
    if len(sys.argv) != 3:
        print("Usage: python add_global_genre.py <input_json_file> <output_json_file>")
        print("\nExample:")
        print("  python add_global_genre.py input/movies.json output/movies_with_global.json")
        sys.exit(1)
    
    input_file = Path(sys.argv[1])
    output_file = Path(sys.argv[2])
    
    # Check if input file exists
    if not input_file.exists():
        print(f"Error: Input file '{input_file}' not found")
        sys.exit(1)
    
    # Create output directory if it doesn't exist
    output_file.parent.mkdir(parents=True, exist_ok=True)
    
    # Process the file
    process_json_file(input_file, output_file)


if __name__ == "__main__":
    main()
