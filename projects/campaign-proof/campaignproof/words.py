"""The words of the client report in English and Bangla."""

from datetime import date

BANGLA_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")
MONTHS = {"en": "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split(),
          "bn": "জানুয়ারি ফেব্রুয়ারি মার্চ এপ্রিল মে জুন জুলাই আগস্ট সেপ্টেম্বর অক্টোবর নভেম্বর ডিসেম্বর".split()}
WEEKDAYS = {"en": "Monday Tuesday Wednesday Thursday Friday Saturday Sunday".split(),
            "bn": "সোমবার মঙ্গলবার বুধবার বৃহস্পতিবার শুক্রবার শনিবার রবিবার".split()}

TEXT = {
    "title": ("Campaign result", "ক্যাম্পেইনের ফলাফল"),
    "sample": ("Sample report with invented data", "নমুনা রিপোর্ট, তথ্যগুলো বানানো"),
    "whole_shop": ("Whole shop", "পুরো দোকান"),
    "up": ("Sales were clearly higher: {lift} above what we expected.", "বিক্রি স্পষ্টভাবে বেড়েছে: স্বাভাবিকের চেয়ে {lift} বেশি।"),
    "down": ("Sales were clearly lower: {lift} below what we expected.", "বিক্রি স্পষ্টভাবে কমেছে: স্বাভাবিকের চেয়ে {lift} কম।"),
    "unclear": ("No clear change. Sales stayed within their normal ups and downs.", "স্পষ্ট কোনো পরিবর্তন নেই। বিক্রি স্বাভাবিক ওঠানামার মধ্যেই ছিল।"),
    "short": ("There is not enough sales history to judge this campaign.", "এই ক্যাম্পেইন বিচার করার মতো যথেষ্ট আগের বিক্রির তথ্য নেই।"),
    "empty": ("There are no orders for these dates yet.", "এই তারিখগুলোর কোনো অর্ডার এখনো নেই।"),
    "actual": ("Sales during the campaign", "ক্যাম্পেইনের সময় বিক্রি"),
    "expected": ("Expected without the campaign", "ক্যাম্পেইন ছাড়া যা হওয়ার কথা"),
    "extra": ("Difference", "পার্থক্য"),
    "range": ("Likely range of the difference", "পার্থক্যের সম্ভাব্য সীমা"),
    "profit": ("Extra gross profit at a {margin} margin", "{margin} মার্জিনে বাড়তি মোট লাভ"),
    "cost": ("Campaign cost", "ক্যাম্পেইনের খরচ"),
    "net": ("Left after the cost", "খরচের পর থাকে"),
    "to": ("{a} to {b}", "{a} থেকে {b}"),
    "unproven": ("The change is not clear, so do not count this money as a result of the campaign.",
                 "পরিবর্তনটা স্পষ্ট নয়, তাই এই টাকাকে ক্যাম্পেইনের ফল হিসেবে ধরবেন না।"),
    "rest_up": ("Sales of all other items were also clearly higher.", "অন্য সব আইটেমের বিক্রিও স্পষ্টভাবে বেড়েছে।"),
    "rest_down": ("Sales of all other items were clearly lower, so part of the gain may have moved from them.",
                  "অন্য সব আইটেমের বিক্রি স্পষ্টভাবে কমেছে, তাই লাভের কিছু অংশ সেখান থেকে সরে আসতে পারে।"),
    "rest_unclear": ("Sales of all other items showed no clear change.", "অন্য সব আইটেমের বিক্রিতে স্পষ্ট পরিবর্তন নেই।"),
    "chart": ("Sales per day", "প্রতিদিনের বিক্রি"),
    "chart_actual": ("Sales", "বিক্রি"),
    "chart_expected": ("Expected", "প্রত্যাশিত"),
    "chart_campaign": ("Campaign", "ক্যাম্পেইন"),
    "how": ("How this was measured", "যেভাবে মাপা হয়েছে"),
    "how_text": ("Each campaign day is compared with the same weekday in the four weeks before. We then repeated the same "
                 "calculation for {runs} earlier periods without this campaign. The result counts as clear only if it lies outside "
                 "nearly all of them.",
                 "ক্যাম্পেইনের প্রতিটি দিনকে আগের চার সপ্তাহের একই বারের সঙ্গে তুলনা করা হয়েছে। এরপর এই ক্যাম্পেইন ছিল না এমন "
                 "আগের {runs}টি সময়ে একই হিসাব করা হয়েছে। ফলাফল প্রায় সবগুলোর বাইরে থাকলেই তাকে স্পষ্ট ধরা হয়।"),
    "caution": ("A holiday, the weather or a price change in the same days can also move sales. This method cannot separate them.",
                "একই সময়ে ছুটি, আবহাওয়া বা দাম বদলের কারণেও বিক্রি বদলাতে পারে। এই পদ্ধতি সেগুলো আলাদা করতে পারে না।"),
    "ideas": ("Ideas for the next step", "পরের ধাপের পরামর্শ"),
    "combo": ("Try a combo of {a} and {b}. {orders} orders already had both.", "{a} আর {b} দিয়ে একটি কম্বো করে দেখুন। {orders}টি অর্ডারে দুটোই ছিল।"),
    "lapsed": ("Win back {count} regular customers who stopped ordering.", "নিয়মিত {count} জন ক্রেতা অর্ডার করা বন্ধ করেছেন, তাঁদের ফিরিয়ে আনুন।"),
    "quiet": ("Test an offer on {weekday}. It has {percent} fewer orders than an average day.",
              "{weekday} একটি অফার দিয়ে দেখুন। এই দিনে গড়ের চেয়ে {percent} কম অর্ডার হয়।"),
    "falling": ("Check {item}. Its sales fell by {percent} in the last 28 days.", "{item} খেয়াল করুন। গত ২৮ দিনে এর বিক্রি {percent} কমেছে।"),
    "prepared": ("Prepared by {name}", "প্রস্তুত করেছে {name}"),
}


class Words:
    """Text, dates and money in one language."""

    def __init__(self, language="en"):
        self.language = language if language in ("en", "bn") else "en"

    def digits(self, text):
        return str(text).translate(BANGLA_DIGITS) if self.language == "bn" else str(text)

    def __call__(self, key, **values):
        text = TEXT[key][self.language == "bn"]
        return text.format(**{name: value if isinstance(value, str) else self.digits(value) for name, value in values.items()})

    def money(self, value):
        """৳1,23,456 with commas as used in Bangladesh."""
        sign, whole = "-" if round(value) < 0 else "", str(abs(round(value)))
        head, tail = whole[:-3], whole[-3:]
        while head:
            head, tail = head[:-2], head[-2:] + "," + tail
        return self.digits(f"{sign}৳{tail}")

    def percent(self, value):
        return self.digits(f"{abs(value):.0%}")

    def day(self, value):
        value = date.fromisoformat(value) if isinstance(value, str) else value
        return self.digits(f"{value.day} {MONTHS[self.language][value.month - 1]} {value.year}")

    def idea(self, key, values):
        values = dict(values)
        if "weekday" in values:
            values["weekday"] = WEEKDAYS[self.language][values["weekday"]]
        if "percent" in values:
            values["percent"] = self.digits(f"{values['percent']}%")
        return self(key, **values)
