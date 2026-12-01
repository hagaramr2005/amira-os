from backend.catalog_groups import approved_targets
from backend.prepare_client import approved_categories
from collections import Counter, defaultdict
from decimal import Decimal
from statistics import mean, pstdev
from datetime import date, timedelta
from ai_engine.pipeline import identity
from backend.brief import classify_lines, BUCKET_LABELS

def analytics(data,state,start=None,end=None):
    invoices = [i for i in data['invoices'] if not i['is_draft'] and i['status']!='CANCELLED'
                and (start is None or i['day']>=start) and (end is None or i['day']<=end)]
    ids = {i['id'] for i in invoices}
    invoice_days = {i['id']:i['day'] for i in invoices}
    daily_units = defaultdict(Decimal)
    catalog = {p['id']:p for p in data['products']}
    categories_by_id = approved_categories(catalog, state)
    unassigned = {"manual": Decimal(0), "unlinked": Decimal(0)}
    unassigned_counts = {"manual": 0, "unlinked": 0}
    reporting_targets = approved_targets(catalog, state)
    lines = [row for row in data['items'] if row['invoice_id'] in ids]
    total = sum(Decimal(str(i['total'])) for i in invoices)
    paid = sum(Decimal(str(i['paid_amount'])) for i in invoices)
    receipts, returned = defaultdict(Decimal), defaultdict(Decimal)
    for rows, destination in ((data['payments'],receipts),(data['refunds'],returned)):
        for row in rows:
            if row['invoice_id'] in ids:
                destination[row['invoice_id']] += Decimal(str(row['amount']))
    pay, refunds = sum(receipts.values()),sum(returned.values())
    discrepancies = []
    for row in invoices:
        gap = Decimal(str(row['paid_amount']))-receipts[row['id']]
        if gap:
            discrepancies.append({'label':row['number'],'value':float(gap),'id':row['id']})
    discrepancies.sort(key=lambda row:-abs(row['value']))
    trend, products, reps, branches, categories = [defaultdict(Decimal) for _ in range(5)]
    units, mapped, unresolved, outliers = 0,0,0,0
    cost, gross = Decimal(0),Decimal(0)
    clean = bool(data.get('clean_mode'))
    cost_lines = 0
    customers = defaultdict(list)
    costs = defaultdict(Decimal)
    price_details = []
    for row in invoices:
        amount = Decimal(str(row['total']))
        trend[row['day']] += amount
        reps['مسؤول مبيعات '+str(row['sales_person_id']) if row['sales_person_id'] else 'غير محدد'] += amount
        branches[row['branch'] or 'غير محدد'] += amount
        if row['customer_id'] is not None:
            customers[row['customer_id']].append(row)
    for line in lines:
        link = line['product_id']
        review = state['reviews'].get(str(line['id']))
        if link not in catalog and review and review['state']=='approved' and review['source_key']==identity(line) and review['chosen'] in catalog:
            link = review['chosen']
            mapped += 1
        if clean and link in catalog and line.get('original_product_id') not in catalog:
            mapped += 1
        p = catalog.get(link)
        if p is None and not (line['product_id'] is None and line['manual_product']):
            unresolved += 1
        amount = Decimal(str(line['line_total']))
        reporting_product = catalog.get(reporting_targets.get(link), p)
        reporting_name = reporting_product.get('reporting_label', reporting_product['name']) if reporting_product else 'غير مصنف'
        if reporting_product:
            products[reporting_name] += amount
            category = categories_by_id.get(reporting_product['id']) or reporting_product['category']
            if category:
                categories[category] += amount
        else:
            reason = 'manual' if line['manual_product'] and link is None else 'unlinked'
            unassigned[reason] += amount
            unassigned_counts[reason] += 1
        qty = Decimal(str(line['quantity']))
        units += qty
        daily_units[invoice_days[line['invoice_id']]] += qty
        # Current approved catalog costs do not establish historical invoice costs.
        historical_cost = line.get('verified_unit_cost') if clean else line['unit_cost_price']
        if historical_cost is not None:
            cost_lines += 1
            line_cost = qty * Decimal(str(historical_cost))
            cost += line_cost
            if reporting_product:
                costs[reporting_name] += line_cost
        gross += amount
        if p and p['sale_price']>0 and abs(line['unit_sale_price']-p['sale_price']) / p['sale_price'] > .40:
            outliers += 1
            if len(price_details)<20:
                price_details.append({'id':line['id'],'name':p['name'],
                                      'historical':float(line['unit_sale_price']),'catalog':float(p['sale_price'])})
    # One shared classification feeds both these totals and the drill-down lines behind every number.
    quality = {key: {'value': Decimal(0), 'count': 0} for key in
               ('category_missing', 'category_provisional', 'manual', 'unlinked', 'unlinked_pending', 'unlinked_other')}
    known_total, known_count = Decimal(0), 0
    left_out = []
    for row in classify_lines(data, state, start, end):
        value = Decimal(str(row['line_total']))
        if row['bucket'] in ('manual', 'unlinked'):
            left_out.append({'name': row['name'], 'value': float(value), 'bucket': row['bucket']})
        if row['bucket'] == 'known':
            known_total += value
            known_count += 1
        else:
            quality[row['bucket']]['value'] += value
            quality[row['bucket']]['count'] += 1
        for tag in row['tags']:
            if tag != row['bucket']:
                quality[tag]['value'] += value
                quality[tag]['count'] += 1
    excluded_value = quality['manual']['value'] + quality['unlinked']['value']
    excluded_count = quality['manual']['count'] + quality['unlinked']['count']
    missing = quality['category_missing']
    ranking_excluded = {
        'products': {'value': float(excluded_value), 'count': excluded_count,
                     'top': sorted(left_out, key=lambda r: -r['value'])[:3]},
        'categories': {'value': float(excluded_value + missing['value']), 'count': excluded_count + missing['count']},
    }
    reconciliation = {
        'invoice_total': float(total), 'line_total': float(gross), 'difference': float(total - gross),
        'known_categories': float(known_total), 'known_count': known_count, 'line_count': len(lines),
    }

    if clean:
        discount = sum((Decimal(str(row['discount_amount'])) for row in invoices), Decimal(0))
        shipping = sum((Decimal(str(row['shipping_price'])) for row in invoices), Decimal(0))
        reconciliation.update(discount=float(discount), shipping=float(shipping),
                              unresolved=float(total - (gross - discount + shipping)))

    def ranked(values):
        return [{'label':k,'value':float(v)} for k,v in sorted(values.items(),key=lambda pair:(-pair[1],pair[0]))[:12]]
    last = date.fromisoformat(max(trend)) if trend else None
    segments = Counter()
    rfm = defaultdict(lambda:[0,0,0,Decimal(0)])
    customer_median = sorted(sum(Decimal(str(r['total'])) for r in rows) for rows in customers.values())
    midpoint = customer_median[len(customer_median)//2] if customer_median else Decimal(0)
    eligible = retained = 0
    cutoff = last-timedelta(days=30) if last else None
    for rows in customers.values():
        days = [date.fromisoformat(r['day']) for r in rows]
        recency = (last-max(days)).days
        spend = sum(Decimal(str(r['total'])) for r in rows)
        if min(days)<=cutoff:
            eligible += 1
            retained += int(max(days)>cutoff)
        segment = 'شراء واحد'
        if len(rows)>1:
            segment = 'متكرر غير حديث' if recency>=30 else 'متكرر حديث · إنفاق مرتفع' if spend>=midpoint else 'متكرر حديث · إنفاق أقل'
        segments[segment] += 1
        stats = rfm[segment]
        stats[0] += 1
        stats[1] += recency
        stats[2] += len(rows)
        stats[3] += spend
    stock_coverage = len({s['product_id'] for s in data['stocks']})
    available = sum(max(0,s['available']) for s in data['stocks']) if data['stocks'] else None
    if clean and stock_coverage < len(catalog):
        available = None
    return dict(clean_mode=clean, cost_covered_lines=cost_lines,
                stock_covered_products=stock_coverage, catalog_size=len(catalog),
                file_mode=bool(data.get('file_mode')),catalog_provided=data.get('catalog_provided',True),revenue=float(total),count=len(invoices),average=float(total/len(invoices)) if invoices else 0,
                trend=[{'label':k,'value':float(v)} for k,v in sorted(trend.items())],
                units_trend=[{'label':k,'value':float(daily_units[k])} for k in sorted(trend)],
                unassigned={key:{'value':float(value),'count':unassigned_counts[key]} for key,value in unassigned.items()},
                products=ranked(products),reps=ranked(reps),branches=ranked(branches),categories=ranked(categories),
                units=float(units),mapped=mapped,unresolved=unresolved,line_count=len(lines),
                collected=float(pay),refunds=float(refunds),recorded_paid=float(paid),discrepancy=float(paid-pay),
                net_collected=float(pay-refunds),line_sales=float(gross),line_cost=float(cost),
                gross_margin=float((gross-cost)/gross*100) if gross and cost_lines == len(lines) and not data.get('file_mode') else None,price_outliers=outliers,
                customers=len(customers),repeat_customers=sum(len(rows)>1 for rows in customers.values()),
                segments=ranked(segments),rfm=[{'label':label,'recency':round(v[1]/v[0],1),'frequency':round(v[2]/v[0],1),
                    'spend':float(v[3]/v[0])} for label,v in sorted(rfm.items())],retention_eligible=eligible,retained=retained,
                product_costs=ranked(costs),price_details=price_details,discrepancies=discrepancies[:20],discrepancy_count=len(discrepancies),available=float(available) if available is not None else None,
                pending=sum(r['state']=='pending' for r in state['reviews'].values()),
                quality={k: {'value': float(v['value']), 'count': v['count']} for k, v in quality.items()},
                ranking_excluded=ranking_excluded,reconciliation=reconciliation,
                quality_labels={k: BUCKET_LABELS[k] for k in quality})

def forecast(trend):
    if not trend:
        return {'mae':None,'baseline':None,'lower':None,'upper':None,'alerts':[],'holdout':0}
    sales = {date.fromisoformat(row['label']): row['value'] for row in trend}
    end = max(sales)
    start = max(min(sales),end-timedelta(days=179))
    daily = [(start+timedelta(days=i),sales.get(start+timedelta(days=i),0)) for i in range((end-start).days+1)]
    if len(daily)<14:
        return {'mae':None,'baseline':None,'lower':None,'upper':None,'alerts':[],'holdout':0}
    train, holdout = daily[:-7],daily[-7:]
    train_values = [value for _,value in train]
    center = mean(train_values)
    radius = 2*pstdev(train_values)
    low, high = max(0,center-radius),max(0,center+radius)
    return dict(mae=mean(abs(value-center) for _,value in holdout),baseline=mean(v for _,v in daily[-7:]),
                lower=low,upper=high,holdout=7,alerts=[{'label':day.isoformat(),'value':value}
                for day,value in holdout if value<low or value>high])

def simulate(metrics,scenario):
    revenue = Decimal(str(metrics['line_sales']))
    units = Decimal(str(metrics['units']))
    factor = lambda value: Decimal(1)+Decimal(str(value))/100
    demand = max(Decimal(0),units*factor(scenario.demand)*factor(scenario.growth))
    price = revenue/units*factor(scenario.price) if units>0 else Decimal(0)
    estimate = demand*price
    available = metrics['available']
    return {'revenue':float(round(estimate,2)),'delta':float(round(estimate-revenue,2)),
            'units':float(round(demand,2)),'unit_price':float(round(price,2)),
            'stock_gap':None if available is None else float(round(max(Decimal(0),demand-Decimal(str(available))),2))}
