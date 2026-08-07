from flask import Blueprint, render_template, Response

main_bp = Blueprint('main', __name__)

_SECURITY_TXT = """\
Contact: mailto:security@kmartel.com
Preferred-Languages: en
Policy: https://insure.kmartel.com/.well-known/security.txt
"""


@main_bp.route('/')
def index():
    return 'Insurance Client Management API'


@main_bp.route('/.well-known/security.txt')
def security_txt():
    return Response(_SECURITY_TXT, mimetype='text/plain')
