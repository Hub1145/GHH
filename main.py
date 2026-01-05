#!/usr/bin/env python3
"""
AlgoBridge Trading Platform - Main Entry Point
Starts the Flask application server for the trading platform.
"""

import os
import sys
import logging
from app import app

def main():
    """Main entry point for the AlgoBridge Trading Platform."""
    
    # Set up logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    logger = logging.getLogger(__name__)
    logger.info("Starting AlgoBridge Trading Platform...")
    
    # Get configuration from environment or use defaults
    host = os.getenv('HOST', '0.0.0.0')
    port = int(os.getenv('PORT', 5000))
    debug = os.getenv('DEBUG', 'True').lower() == 'true'
    
    logger.info(f"Server starting on {host}:{port}")
    logger.info(f"Debug mode: {debug}")
    logger.info(f"Environment: {app.config.get('ENVIRONMENT', 'development')}")
    
    try:
        # Run the Flask application
        app.run(
            host=host,
            port=port,
            debug=debug
        )
    except KeyboardInterrupt:
        logger.info("Server shutdown requested by user")
    except Exception as e:
        logger.error(f"Server error: {e}")
        sys.exit(1)

if __name__ == '__main__':
    main()