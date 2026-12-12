import pytz

def format_float_time(value, options=None):
    if value is False:
        return ""

    options = options or {}
    is_negative = value < 0
    value = abs(value)

    hour = int(value)
    milli_sec_left = round(value * 3600000) - hour * 3600000
    min_ = milli_sec_left / 60000
    if options.get('displaySeconds'):
        min_ = int(min_)
    else:
        min_ = round(min_)
    if min_ == 60:
        min_ = 0
        hour += 1
    min_ = str(min_).zfill(2)
    if not options.get('noLeadingZeroHour'):
        hour = str(hour).zfill(2)
    sec = ""
    if options.get('displaySeconds'):
        sec = ":" + str(int((milli_sec_left % 60000) / 1000)).zfill(2)
    return ( f"{'-' if is_negative else ''}{hour}:{min_}{sec}")

def parse_time_to_float(time_string):
    is_negative = False
    if time_string[0] == "-":
        is_negative = True
        time_string = time_string[1:]

    hours, minutes = map(int, time_string.split(":"))
    total_minutes = hours * 60 + minutes

    # Convert to decimal time
    decimal_time = total_minutes / 60

    if is_negative:
        decimal_time *= -1

    return decimal_time

def convert_to_local(tz, dt):
        return dt.astimezone(tz)

def convert_to_utc(request_dt):
    return request_dt.astimezone(pytz.utc).replace(tzinfo=None)
