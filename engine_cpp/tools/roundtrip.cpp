// reads each JSON file named, writes it again; prints "same" or "DIFFERENT" per file and exits 1 if any differ
#include "../src/json.hpp"
#include <fstream>
#include <iostream>
#include <sstream>
int main(int argc, char** argv) {
    int bad = 0; size_t bytes = 0;
    for (int k = 1; k < argc; k++) {
        std::ifstream f(argv[k], std::ios::binary); std::stringstream ss; ss << f.rdbuf(); std::string text = ss.str();
        try {
            std::string out = asim::dump(asim::parse(text));
            bytes += text.size();
            if (out != text) {
                bad++; size_t i = 0; while (i < out.size() && i < text.size() && out[i] == text[i]) i++;
                std::cout << "DIFFERENT " << argv[k] << " at byte " << i << ": file \"" << text.substr(i > 20 ? i - 20 : 0, 60) << "\" engine \"" << out.substr(i > 20 ? i - 20 : 0, 60) << "\"\n";
            }
        } catch (const asim::ParseError& e) { bad++; std::cout << "UNREADABLE " << argv[k] << ": " << e.what << " at byte " << e.at << "\n"; }
    }
    std::cout << (argc - 1) << " files, " << bytes << " bytes, " << bad << " different\n";
    return bad ? 1 : 0;
}
