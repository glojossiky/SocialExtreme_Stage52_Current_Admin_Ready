import json
from flask import Blueprint, render_template, request, redirect, url_for, flash, abort
from flask_login import login_required, current_user
from sqlalchemy import or_, desc
from . import db
from .models import Listing, ListingDetail, ListingImage, ListingFavorite, ListingInquiry, MarketplaceOrder, User, Notification, AnalyticsEvent, now

bp=Blueprint('marketplace', __name__, url_prefix='/exchange-zone')

CATEGORIES=['General','Electronics','Fashion','Home & Living','Vehicles','Property','Services','Food & Agriculture','Jobs','Other']
CONDITIONS=['new','used','refurbished','service']
ORDER_STATUSES={'requested','accepted','declined','cancelled','completed'}

def log(name, **data):
    db.session.add(AnalyticsEvent(user_id=current_user.id,name=name,metadata_json=json.dumps(data)))

def money_to_minor(raw):
    try:
        value=float(raw)
        if value < 0 or value > 10_000_000_000: return None
        return int(round(value*100))
    except (TypeError,ValueError):
        return None

@bp.get('/')
@login_required
def index():
    q=request.args.get('q','').strip(); category=request.args.get('category','').strip();
    query=Listing.query.filter_by(status='active')
    if q:
        query=query.join(ListingDetail, isouter=True).filter(or_(Listing.title.ilike(f'%{q}%'),Listing.description.ilike(f'%{q}%'),ListingDetail.location.ilike(f'%{q}%')))
    if category in CATEGORIES: query=query.join(ListingDetail, isouter=True).filter(ListingDetail.category==category)
    listings=query.order_by(desc(Listing.created_at)).limit(60).all()
    return render_template('marketplace.html', listings=listings, q=q, category=category, categories=CATEGORIES)

@bp.post('/create')
@login_required
def create():
    title=request.form.get('title','').strip(); description=request.form.get('description','').strip()
    category=request.form.get('category','General'); condition=request.form.get('condition','new'); location=request.form.get('location','').strip()
    price=money_to_minor(request.form.get('price','0')); image_url=request.form.get('image_url','').strip()
    if not title or len(title)>200 or not description or price is None or category not in CATEGORIES or condition not in CONDITIONS:
        flash('Please provide valid listing details and a non-negative price.','error'); return redirect(url_for('marketplace.index'))
    listing=Listing(seller_id=current_user.id,title=title,description=description[:5000],amount_minor=price,currency='NGN',status='active')
    db.session.add(listing); db.session.flush()
    db.session.add(ListingDetail(listing_id=listing.id,category=category,condition=condition,location=location[:200]))
    if image_url: db.session.add(ListingImage(listing_id=listing.id,media_url=image_url[:1000]))
    log('listing_created',listing_id=listing.id,category=category); db.session.commit()
    flash('Your Exchange Zone listing is live.','success'); return redirect(url_for('marketplace.detail',listing_id=listing.id))

@bp.get('/listing/<int:listing_id>')
@login_required
def detail(listing_id):
    listing=db.session.get(Listing,listing_id) or abort(404)
    if listing.status!='active' and listing.seller_id!=current_user.id: abort(404)
    favorite=ListingFavorite.query.filter_by(listing_id=listing.id,user_id=current_user.id).first() is not None
    inquiries=ListingInquiry.query.filter_by(listing_id=listing.id).order_by(desc(ListingInquiry.created_at)).limit(30).all() if listing.seller_id==current_user.id else []
    return render_template('listing_detail.html',listing=listing,favorite=favorite,inquiries=inquiries)

@bp.post('/listing/<int:listing_id>/favorite')
@login_required
def favorite(listing_id):
    listing=db.session.get(Listing,listing_id) or abort(404)
    row=ListingFavorite.query.filter_by(listing_id=listing.id,user_id=current_user.id).first()
    if row: db.session.delete(row)
    else: db.session.add(ListingFavorite(listing_id=listing.id,user_id=current_user.id)); log('listing_favorited',listing_id=listing.id)
    db.session.commit(); return redirect(request.referrer or url_for('marketplace.detail',listing_id=listing.id))

@bp.post('/listing/<int:listing_id>/inquire')
@login_required
def inquire(listing_id):
    listing=db.session.get(Listing,listing_id) or abort(404)
    if listing.seller_id==current_user.id: flash('You cannot inquire about your own listing.','error'); return redirect(url_for('marketplace.detail',listing_id=listing.id))
    message=request.form.get('message','').strip()
    if not message or len(message)>2000: flash('Enter an inquiry up to 2,000 characters.','error'); return redirect(url_for('marketplace.detail',listing_id=listing.id))
    db.session.add(ListingInquiry(listing_id=listing.id,buyer_id=current_user.id,message=message))
    db.session.add(Notification(user_id=listing.seller_id,kind='marketplace_inquiry',message=f'@{current_user.username} inquired about “{listing.title}”.'))
    log('listing_inquiry',listing_id=listing.id); db.session.commit(); flash('Your inquiry was sent to the seller.','success')
    return redirect(url_for('marketplace.detail',listing_id=listing.id))

@bp.post('/listing/<int:listing_id>/request-order')
@login_required
def request_order(listing_id):
    listing=db.session.get(Listing,listing_id) or abort(404)
    if listing.status!='active' or listing.seller_id==current_user.id: flash('This listing cannot be ordered by this account.','error'); return redirect(url_for('marketplace.detail',listing_id=listing.id))
    existing=MarketplaceOrder.query.filter_by(listing_id=listing.id,buyer_id=current_user.id).filter(MarketplaceOrder.status.in_(['requested','accepted'])).first()
    if existing: flash('You already have an active order request for this listing.','error'); return redirect(url_for('marketplace.detail',listing_id=listing.id))
    order=MarketplaceOrder(listing_id=listing.id,buyer_id=current_user.id,seller_id=listing.seller_id,amount_minor=listing.amount_minor,currency=listing.currency,status='requested')
    db.session.add(order); db.session.add(Notification(user_id=listing.seller_id,kind='marketplace_order',message=f'@{current_user.username} requested to order “{listing.title}”.')); log('order_requested',listing_id=listing.id); db.session.commit()
    flash('Order request created. Payment is not collected in Stage 7.','success'); return redirect(url_for('marketplace.my_orders'))

@bp.get('/orders')
@login_required
def my_orders():
    buying=MarketplaceOrder.query.filter_by(buyer_id=current_user.id).order_by(desc(MarketplaceOrder.created_at)).limit(50).all()
    selling=MarketplaceOrder.query.filter_by(seller_id=current_user.id).order_by(desc(MarketplaceOrder.created_at)).limit(50).all()
    return render_template('marketplace_orders.html',buying=buying,selling=selling)

@bp.post('/orders/<int:order_id>/status')
@login_required
def order_status(order_id):
    order=db.session.get(MarketplaceOrder,order_id) or abort(404)
    status=request.form.get('status','')
    if status not in ORDER_STATUSES: abort(400)
    if current_user.id==order.seller_id and status in {'accepted','declined','completed'}:
        order.status=status
    elif current_user.id==order.buyer_id and status=='cancelled' and order.status in {'requested','accepted'}:
        order.status=status
    else: abort(403)
    order.updated_at=now()
    recipient=order.buyer_id if current_user.id==order.seller_id else order.seller_id
    db.session.add(Notification(user_id=recipient,kind='marketplace_order_update',message=f'Order #{order.id} status changed to {status}.'))
    log('order_status_changed',order_id=order.id,status=status); db.session.commit()
    return redirect(url_for('marketplace.my_orders'))

@bp.post('/listing/<int:listing_id>/close')
@login_required
def close_listing(listing_id):
    listing=db.session.get(Listing,listing_id) or abort(404)
    if listing.seller_id!=current_user.id: abort(403)
    listing.status='closed'; db.session.commit(); flash('Listing closed.','success'); return redirect(url_for('marketplace.my_orders'))

@bp.get('/api/listings')
@login_required
def api_listings():
    listings=Listing.query.filter_by(status='active').order_by(desc(Listing.created_at)).limit(50).all()
    return {'listings':[{'id':x.id,'title':x.title,'description':x.description,'amount_minor':x.amount_minor,'currency':x.currency,'seller_id':x.seller_id,'created_at':x.created_at.isoformat()} for x in listings]}
