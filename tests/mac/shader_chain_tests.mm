// Every shader of the engine, from its HLSL to a program that Metal accepts: shader_chain_tests <folder with the .hlsl files and list.txt>
// A name after the folder (file:entry) does that one alone. Each line of list.txt: file entry profile. With VAL_KEEP=1, what was made stays next to each one.
#import <Foundation/Foundation.h>
#import <Metal/Metal.h>
#include "platform/mac/shader_chain.h"
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <sstream>

int main(int argc, char** argv) {
    if (argc < 2) return 2;
    std::setvbuf(stdout, nullptr, _IOLBF, 0);
    @autoreleasepool {
        const id<MTLDevice> device = MTLCreateSystemDefaultDevice();
        if (!device) {
            std::puts("FAIL no Metal device");
            return 1;
        }
        const std::string folder = std::string(argv[1]) + "/";
        std::ifstream list(folder + "list.txt");
        int failures = 0, all = 0;
        for (std::string file, entry, profile; list >> file >> entry >> profile;) {
            if (argc > 2 && file + ":" + entry != argv[2]) continue;
            all++;
            std::stringstream text;
            text << std::ifstream(folder + file).rdbuf();
            const std::string source = text.str(), name = file + ":" + entry;
            std::vector<char> dxbc;
            std::string why, step = "HLSL";
            shaders::Program p;
            bool ok = shaders::compile(source.data(), source.size(), entry.c_str(), profile.c_str(), dxbc, why);
            if (ok) {
                step = "translation";
                ok = shaders::translate(dxbc.data(), dxbc.size(), p, why);
            }
            if (ok) {
                step = "Metal";
                if (std::getenv("VAL_KEEP")) std::ofstream(folder + file + "." + entry + ".metal") << p.source;
                NSError* error = nil;
                const id<MTLLibrary> library = [device newLibraryWithSource:@(p.source.c_str()) options:nil error:&error];
                ok = library && [library newFunctionWithName:@(p.entry.c_str())];
                if (!ok) why = error ? error.localizedDescription.UTF8String : "no such function: " + p.entry;
            }
            failures += !ok;
            if (ok) std::printf("ok   %s\n", name.c_str());
            else std::printf("FAIL %s, %s: %.700s\n", name.c_str(), step.c_str(), why.c_str());
        }
        std::printf("%d of %d\n", all - failures, all);
        return failures || !all ? 1 : 0;
    }
}
