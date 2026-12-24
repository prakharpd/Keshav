"""Every tool, the ones needed most first, and when each one is offered."""

from backend.agent import memory
from backend.mcp.tools import outside_tools
from backend.tools.base import Tool
from backend.tools.calculator import calculate
from backend.tools.contract import check_contract
from backend.tools.file_changes import EDIT_FIELDS, WRITE_FIELDS, edit_file, overwrite_check, write_file
from backend.tools.files import list_files, read_file
from backend.tools.open_page import open_page
from backend.tools.page_actions import TYPE_FIELDS, check_click, click_on, go_back, type_into
from backend.tools.page_reading import read_page
from backend.tools.pictures import find_pictures
from backend.tools.screen import look_at_screen
from backend.tools.shell import run_command, why_ask
from backend.tools.shop import shop_price
from backend.tools.site_search import can_search_site, search_site
from backend.tools.weather import weather
from backend.tools.web_search import web_search
from backend.tools.when import about_files, about_page, can_edit, can_go_back, can_open, can_use_page, can_write, has, has_sum

TOOLS = (
    Tool("web_search", "find facts on the internet: who holds a job, news, latest versions, prices, ages, dates, "
                       "who made something", web_search, browser=True),
    Tool("open_page", "visit a website the user named, or a link from the last list", open_page, can_open, browser=True),
    Tool("search_site", "use the search box of the website the user named; input is the words to look for", search_site,
         can_search_site, browser=True),
    Tool("read_page", "read the page that is open in the browser now", read_page, about_page, browser=True),
    Tool("write_file", "create a new file", write_file, can_write, WRITE_FIELDS, overwrite_check),
    Tool("edit_file", "add to or change a file that already exists", edit_file, can_edit, EDIT_FIELDS),
    Tool("read_file", "show what is inside a file", read_file, about_files),
    Tool("weather", "weather now and the forecast for a city; input is the city", weather,
         has("weather|temperature|forecast|rain\\w*|sunny|humid\\w*|snow\\w*|umbrella|hot|cold")),
    Tool("shop_price", "live prices of a product in online shops; input is the product", shop_price,
         has("price|prices|cost|buy|cheap\\w*|deal|shop|amazon|flipkart|myntra|meesho|ajio|nykaa|rs|rupees"),
         browser=True),
    Tool("find_images", "find and show pictures; input is what they should show", find_pictures,
         has("pictures?|images?|photos?|pics?|wallpapers?|show me (a|an|some)")),
    Tool("calculate", "exact arithmetic; input is the sum, like (12+5)*3", calculate, has_sum),
    Tool("list_files", "list the files in a folder", list_files, about_files),
    Tool("run_command", "run a command in the Windows terminal; input is the command", run_command,
         has("run|execute|command|terminal|shell|powershell|cmd|install|pip|git|ping|ipconfig|python script"),
         ask_first=why_ask),
    memory.TOOL,
    Tool("click_on", "click a link or button on the open page; input is what to click", click_on,
         can_use_page, ask_first=check_click, browser=True),
    Tool("type_into", "type into a box on the open page", type_into, can_use_page, TYPE_FIELDS, browser=True),
    Tool("go_back", "go back to the page before", go_back, can_go_back, browser=True),
    Tool("look_at_screen", "take a screenshot and name the active window", look_at_screen,
         has("screenshot|screen|active window")),
    Tool("check_contract", "scan a contract for risky clauses; input is the file", check_contract,
         has("contract|agreement|clauses?|terms")),
)


def all_tools():
    return list(TOOLS) + outside_tools()
