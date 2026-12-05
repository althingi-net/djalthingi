import os
from cloudscraper import create_scraper
from datetime import datetime

from lxml import etree

from djalthingi import althingi_settings
from djalthingi.exceptions import AlthingiException
from time import sleep
from time import time

xml_urls = {
    "CATEGORIES_LIST_URL": "http://www.althingi.is/altext/xml/efnisflokkar/",
    "COMMITTEE_AGENDA_LIST_URL": "http://www.althingi.is/altext/xml/nefndarfundir/?lthing=%d",
    "COMMITTEE_AGENDA_URL": "http://www.althingi.is/altext/xml/nefndarfundir/nefndarfundur/?dagskrarnumer=%d",
    "COMMITTEE_FULL_LIST_URL": "http://www.althingi.is/altext/xml/nefndir/",
    "COMMITTEE_LIST_URL": "http://www.althingi.is/altext/xml/nefndir/?lthing=%d",
    "COMMITTEE_SEATS_URL": "http://www.althingi.is/altext/xml/thingmenn/thingmadur/nefndaseta/?nr=%d",
    "CONSTITUENCIES_URL": "http://www.althingi.is/altext/xml/kjordaemi/?lthing=%d",
    "DOCUMENT_URL": "http://www.althingi.is/altext/xml/thingskjol/thingskjal/?lthing=%d&skjalnr=%d",
    "ISSUE_LIST_URL": "http://www.althingi.is/altext/xml/thingmalalisti/?lthing=%d",
    "ISSUE_URL": "http://www.althingi.is/altext/xml/thingmalalisti/thingmal/?lthing=%d&malnr=%d",
    "ISSUE_SUMMARY_URL": "http://www.althingi.is/altext/xml/samantektir/samantekt/?lthing=%d&malnr=%d",
    "MINISTER_LIST_URL": "http://www.althingi.is/altext/xml/radherraembaetti/?lthing=%d",
    "MINISTER_SEATS_URL": "http://www.althingi.is/altext/xml/radherrar/radherraseta/?nr=%d",
    "PARLIAMENT_URL": "http://www.althingi.is/altext/xml/loggjafarthing/?lthing=%d",
    "PARTIES_URL": "http://www.althingi.is/altext/xml/thingflokkar/?lthing=%d",
    "PERSON_URL": "http://www.althingi.is/altext/xml/thingmenn/thingmadur/?nr=%d",
    "PERSONS_MPS_URL": "http://www.althingi.is/altext/xml/thingmenn/?lthing=%d",
    "PERSONS_MINISTERS_URL": "http://www.althingi.is/altext/xml/radherrar/?lthing=%d",
    "PRESIDENT_LIST_URL": "http://www.althingi.is/altext/xml/forsetar/?lthing=%d",
    "SESSION_AGENDA_URL": "http://www.althingi.is/altext/xml/dagskra/thingfundur/?lthing=%d&fundur=%d",
    "SESSION_LIST_URL": "http://www.althingi.is/altext/xml/thingfundir/?lthing=%d",
    "SESSION_NEXT_AGENDA_URL": "http://www.althingi.is/altext/xml/dagskra/thingfundur/",
    "SPEECHES_URL": "http://www.althingi.is/altext/xml/raedulisti/?lthing=%d",
    "SEATS_URL": "http://www.althingi.is/altext/xml/thingmenn/thingmadur/thingseta/?nr=%d",
    "VOTE_CASTING_URL": "http://www.althingi.is/altext/xml/atkvaedagreidslur/atkvaedagreidsla/?numer=%d",
    "VOTE_CASTINGS_URL": "http://www.althingi.is/altext/xml/atkvaedagreidslur/?lthing=%d",
}

# Seconds for which a cached file is used instead of fetching remotely, even
# when XML_USE_CACHE is not set. One entry per key in xml_urls.
CACHE_LIFETIME_SMALL = 60 * 30
CACHE_LIFETIME_DAY = 60 * 60 * 24
CACHE_LIFETIME_MONTH = CACHE_LIFETIME_DAY * 30
xml_cache_lifetimes = {
    name: CACHE_LIFETIME_SMALL for name in xml_urls
}
xml_cache_lifetimes["CATEGORIES_LIST_URL"] = CACHE_LIFETIME_MONTH
xml_cache_lifetimes["COMMITTEE_AGENDA_URL"] = CACHE_LIFETIME_DAY
xml_cache_lifetimes["COMMITTEE_FULL_LIST_URL"] = CACHE_LIFETIME_DAY
xml_cache_lifetimes["COMMITTEE_LIST_URL"] = CACHE_LIFETIME_DAY
xml_cache_lifetimes["COMMITTEE_SEATS_URL"] = CACHE_LIFETIME_DAY
xml_cache_lifetimes["CONSTITUENCIES_URL"] = CACHE_LIFETIME_DAY
xml_cache_lifetimes["DOCUMENT_URL"] = CACHE_LIFETIME_MONTH
xml_cache_lifetimes["PARTIES_URL"] = CACHE_LIFETIME_DAY
xml_cache_lifetimes["MINISTER_LIST_URL"] = CACHE_LIFETIME_DAY
xml_cache_lifetimes["MINISTER_SEATS_URL"] = CACHE_LIFETIME_DAY
xml_cache_lifetimes["PARLIAMENT_URL"] = CACHE_LIFETIME_DAY
xml_cache_lifetimes["PERSON_URL"] = CACHE_LIFETIME_MONTH
xml_cache_lifetimes["PERSONS_MINISTERS_URL"] = CACHE_LIFETIME_DAY
xml_cache_lifetimes["PERSONS_MPS_URL"] = CACHE_LIFETIME_DAY
xml_cache_lifetimes["PRESIDENT_LIST_URL"] = CACHE_LIFETIME_DAY
xml_cache_lifetimes["SEATS_URL"] = CACHE_LIFETIME_DAY
xml_cache_lifetimes["VOTE_CASTING_URL"] = CACHE_LIFETIME_MONTH

# Construct cached XML filename.
def xml_cache_filename(xml_url_name, *args, **kwargs):
    filename = xml_url_name

    for arg in args:
        filename += ".%d" % arg

    if "days" in kwargs and kwargs["days"] is not None:
        filename += ".days_%d" % kwargs["days"]

    return os.path.join(althingi_settings.XML_CACHE_DIR, "%s.xml" % filename)


# Retrieve XML and cache it
def get_xml(xml_url_name, *args, **kwargs):
    cache_filename = xml_cache_filename(xml_url_name, *args, **kwargs)

    def get_xml_content():
        """
        Internal function to abstract the cache away.
        """
        if not os.path.isdir(althingi_settings.XML_CACHE_DIR):
            os.makedirs(althingi_settings.XML_CACHE_DIR)

        if os.path.isfile(cache_filename):
            cache_age = time() - os.path.getmtime(cache_filename)
            if (
                althingi_settings.XML_USE_CACHE
                or cache_age < xml_cache_lifetimes[xml_url_name]
            ):
                print("Using cache '%s'" % cache_filename)
                with open(cache_filename, "r") as f:
                    return f.read()

        url = xml_urls[xml_url_name] % args

        if "days" in kwargs and kwargs["days"] is not None:
            url += "&" if "?" in url else "?"
            url += "dagar=%d" % kwargs["days"]

        xml_content = get_response(url).text

        # Write the XML contents to cache file.
        with open(cache_filename, "w") as f:
            f.write(xml_content)

        return xml_content

    # We sporadically get some kind of error document that makes no sense in
    # an XML context, instead of the XML content we expect. So we'll try a
    # couple of times.
    tries = 2
    while tries > 0:
        try:
            xml_content = get_xml_content()
            result = etree.fromstring(xml_content.encode("utf-8"))
            return result
        except etree.XMLSyntaxError as ex:

            if tries > 0:
                # Sleeping for an arbitrary amount of time, hoping that the
                # error goes away in the meantime.
                sleep(2)
                tries -= 1
                continue

            # List of strings of errors that we would like to suppress because we
            # already know that we're not going to do anything about them.
            suppressed_errors = [
                # Random/unknown errors on XML provider's side are shown as HTML,
                # not XML. This happens sporadically and there's nothing we can do
                # about it except try again.
                "Entity 'THORN' not defined",
            ]
            for suppressed_error in suppressed_errors:
                if suppressed_error in ex.msg:
                    print(
                        "Known but unspecified, unrecoverable error received from remote host. Quitting."
                    )
                    quit()

            # When XML breaks, we'll want to save the document so that it can be
            # researched by whoever receives notification of the error. Optional
            # and configurable through settings variable.
            if althingi_settings.XML_SAVE_INVALID:

                if not os.path.isdir(althingi_settings.XML_ERROR_DIR):
                    os.makedirs(althingi_settings.XML_ERROR_DIR)

                filename = "%s.%s" % (
                    datetime.now().strftime("%Y-%m-%d.%H-%M-%S"),
                    os.path.basename(cache_filename),
                )
                with open(
                    os.path.join(althingi_settings.XML_ERROR_DIR, filename), "w"
                ) as f:
                    f.write(xml_content)

            # Pass on exception so that it gets caught by runtime environment.
            raise


# Clear XML cache.
def clear_xml_cache():
    for filename in os.listdir(althingi_settings.XML_CACHE_DIR):
        fullpath = os.path.join(althingi_settings.XML_CACHE_DIR, filename)
        if os.path.isfile(fullpath):
            os.unlink(fullpath)


def get_response(web_url):

    # Arbitrarily sleep for one second to keep the guards at bay?
    COURTEOUS_SECONDS = 2
    print("Courteously sleeping for %d second..." % COURTEOUS_SECONDS, end="", flush=True)
    sleep(COURTEOUS_SECONDS)
    print(" done")

    # cloudscraper's 403 auto-refresh deadlocks (re-entrant request() waits
    # forever on its own concurrent-request limit), so disable it. Failures are
    # handled by the retry loop below.
    scraper = create_scraper(auto_refresh_on_403=False)

    retry_count = 5

    # Increments with every failed request.
    wait_time = 2

    response = None
    success = False
    while not success and retry_count > 0:
        try:
            print("Fetching '%s'..." % web_url, end="", flush=True)
            response = scraper.get(
                web_url,
                timeout=althingi_settings.REMOTE_CONTENT_TIMEOUT,
            )

            if response.status_code != 200:
                raise AlthingiException(
                    "Got unexpected HTTP code %d from: %s" % (
                        response.status_code,
                        web_url
                    )
                )

            success = True
            scraper.close()

            print(" done")

        except (AlthingiException, IOError):
            print(" failed")

            wait_time = wait_time * 2

            retry_count = retry_count - 1

            # Waiting a bit before trying again.
            print("Waiting %d seconds (%d retries remaining)..." % (
                wait_time,
                retry_count,
            ), end="", flush=True)
            for second in range(0, wait_time):
                sleep(1)
                print(".", end="", flush=True)
            print(" done")

    if success:
        return response

    # Raised rather than quitting, so that callers can decide whether to move on.
    raise AlthingiException("Failed retrieving URL: %s" % web_url)
