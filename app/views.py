from flask import Blueprint, render_template, Response

main_bp = Blueprint('main', __name__)

_SECURITY_TXT = """\
Contact: mailto:security@kmartel.com
Expires: 2027-10-16T00:00:00.000Z
Preferred-Languages: en
"""


@main_bp.route('/')
def index():
    return 'Insurance Client Management API'


@main_bp.route('/.well-known/security.txt')
def security_txt():
    return Response(_SECURITY_TXT, mimetype='text/plain')
