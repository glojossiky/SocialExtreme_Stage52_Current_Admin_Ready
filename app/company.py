from flask import Blueprint, render_template
from .models import BrandProfile
bp=Blueprint('company',__name__,url_prefix='/company')
@bp.get('/')
def home():
    brand=BrandProfile.query.filter_by(slug='social-extreme').first()
    return render_template('company.html',brand=brand)
@bp.get('/launch')
def launch():
    return render_template('launch.html')
