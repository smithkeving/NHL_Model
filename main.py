"""
Cloud Run entry point for NHL betting workflow.

This Flask app receives HTTP requests (from Cloud Scheduler) and triggers the workflow.
"""
from flask import Flask, request, jsonify
import logging
import os
from datetime import datetime

from gcp_workflow import run_workflow

app = Flask(__name__)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@app.route('/', methods=['GET', 'POST'])
def handler():
    """
    Handle Cloud Scheduler requests.
    
    GET: Health check
    POST: Trigger workflow
    """
    if request.method == 'GET':
        return jsonify({
            'status': 'ok',
            'service': 'nhl-betting-workflow',
            'timestamp': datetime.now().isoformat()
        }), 200
    
    # POST request - trigger workflow
    logger.info("Workflow triggered via HTTP request")
    
    try:
        # Optional: Verify request (e.g., check for secret header)
        # secret = request.headers.get('X-Workflow-Secret')
        # expected_secret = os.getenv('WORKFLOW_SECRET')
        # if expected_secret and secret != expected_secret:
        #     return jsonify({'error': 'Unauthorized'}), 401
        
        # Run the workflow
        result = run_workflow()
        
        # Format response
        response = {
            'status': result['status'],
            'steps_completed': result['steps_completed'],
            'recommendations_count': result['recommendations_count'],
            'recommendations': result['recommendations'],
            'timestamp': datetime.now().isoformat()
        }
        
        if result['errors']:
            response['errors'] = result['errors']
        
        # Return appropriate status code
        status_code = 200
        if result['status'] == 'error':
            status_code = 500
        elif result['status'] == 'partial':
            status_code = 207  # Multi-Status
        
        return jsonify(response), status_code
        
    except Exception as e:
        logger.error(f"Error handling request: {e}", exc_info=True)
        return jsonify({
            'status': 'error',
            'error': str(e),
            'timestamp': datetime.now().isoformat()
        }), 500


@app.route('/health', methods=['GET'])
def health():
    """Health check endpoint."""
    return jsonify({'status': 'healthy'}), 200


if __name__ == '__main__':
    # For local testing
    port = int(os.environ.get('PORT', 8080))
    app.run(host='0.0.0.0', port=port, debug=False)

