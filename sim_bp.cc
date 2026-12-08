#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "sim_bp.h"

/*  argc holds the number of command line arguments
    argv[] holds the commands themselves

    Example:-
    sim bimodal 6 gcc_trace.txt
    argc = 4
    argv[0] = "sim"
    argv[1] = "bimodal"
    argv[2] = "6"
    ... and so on
*/
int main (int argc, char* argv[])
{
    FILE *FP;               // File handler
    char *trace_file;       // Variable that holds trace file name;
    bp_params params;       // look at sim_bp.h header file for the the definition of struct bp_params
    char outcome;           // Variable holds branch outcome
    unsigned long int addr; // Variable holds the address read from input file
    
    if (!(argc == 4 || argc == 5 || argc == 7))
    {
        printf("Error: Wrong number of inputs:%d\n", argc-1);
        exit(EXIT_FAILURE);
    }
    
    params.bp_name  = argv[1];
    
    // strtoul() converts char* to unsigned long. It is included in <stdlib.h>
    if(strcmp(params.bp_name, "bimodal") == 0)              // Bimodal
    {
        if(argc != 4)
        {
            printf("Error: %s wrong number of inputs:%d\n", params.bp_name, argc-1);
            exit(EXIT_FAILURE);
        }
        params.M2       = strtoul(argv[2], NULL, 10);
        trace_file      = argv[3];
        printf("COMMAND\n%s %s %lu %s\n", argv[0], params.bp_name, params.M2, trace_file);
    }
    else if(strcmp(params.bp_name, "gshare") == 0)          // Gshare
    {
        if(argc != 5)
        {
            printf("Error: %s wrong number of inputs:%d\n", params.bp_name, argc-1);
            exit(EXIT_FAILURE);
        }
        params.M1       = strtoul(argv[2], NULL, 10);
        params.N        = strtoul(argv[3], NULL, 10);
        trace_file      = argv[4];
        printf("COMMAND\n%s %s %lu %lu %s\n", argv[0], params.bp_name, params.M1, params.N, trace_file);

    }
    else if(strcmp(params.bp_name, "hybrid") == 0)          // Hybrid
    {
        if(argc != 7)
        {
            printf("Error: %s wrong number of inputs:%d\n", params.bp_name, argc-1);
            exit(EXIT_FAILURE);
        }
        params.K        = strtoul(argv[2], NULL, 10);
        params.M1       = strtoul(argv[3], NULL, 10);
        params.N        = strtoul(argv[4], NULL, 10);
        params.M2       = strtoul(argv[5], NULL, 10);
        trace_file      = argv[6];
        printf("COMMAND\n%s %s %lu %lu %lu %lu %s\n", argv[0], params.bp_name, params.K, params.M1, params.N, params.M2, trace_file);

    }
    else
    {
        printf("Error: Wrong branch predictor name:%s\n", params.bp_name);
        exit(EXIT_FAILURE);
    }
    
    // Open trace_file in read mode
    FP = fopen(trace_file, "r");
    if(FP == NULL)
    {
        // Throw error and exit if fopen() failed
        printf("Error: Unable to open file %s\n", trace_file);
        exit(EXIT_FAILURE);
    }
    
    char str[2];
    uint32_t predictions = 0;
    uint32_t mispredictions = 0;


    if (strcmp(params.bp_name, "bimodal") == 0) {

        predictor p = predictor(params.M2, 0);

        while(fscanf(FP, "%lx %s", &addr, str) != EOF)
        {
            
            outcome = str[0];
            predictions++;
            long unsigned int idx = p.getIndex(addr);
            bool actual = (outcome == 't');
            bool prediction = p.predict(idx);
            if (prediction != actual) {
                mispredictions++;
            }
            p.update(idx, actual);
        }

        printf("OUTPUT\n");
        printf(" number of predictions:    %lu\n", predictions);
        printf(" number of mispredictions: %lu\n", mispredictions);
        printf(" misprediction rate:       %.2f%%\n", 100.0 * mispredictions / predictions);
        printf("FINAL BIMODAL CONTENTS\n");
        p.printContents();
    }

    else if (strcmp(params.bp_name, "gshare") == 0) {

        predictor p = predictor(params.M1, params.N);

        while(fscanf(FP, "%lx %s", &addr, str) != EOF)
        {
            
            outcome = str[0];
            predictions++;
            long unsigned int idx = p.getIndex(addr);
            bool actual = (outcome == 't');
            bool prediction = p.predict(idx);
            if (prediction != actual) {
                mispredictions++;
            }
            p.update(idx, actual);
            p.shift(actual);
        }

        printf("OUTPUT\n");
        printf(" number of predictions:    %lu\n", predictions);
        printf(" number of mispredictions: %lu\n", mispredictions);
        printf(" misprediction rate:       %.2f%%\n", 100.0 * mispredictions / predictions);
        printf("FINAL GSHARE CONTENTS\n");
        p.printContents();
    }

    else if (strcmp(params.bp_name, "hybrid") == 0) {

        hybridPredictor p = hybridPredictor(params.K, params.M1, params.M2, params.N);

        while(fscanf(FP, "%lx %s", &addr, str) != EOF)
        {
            
            outcome = str[0];
            predictions++;
            long unsigned int idx = p.getBranchIndex(addr);
            bool actual = (outcome == 't');
            bool bi = p.predictBimodal(addr);
            bool gs = p.predictGshare(addr);
            bool prediction = p.overallPredict(bi, gs, addr);
            if (prediction != actual) {
                mispredictions++;
            }
            p.updatePredictors(addr, actual);
            p.update(idx, gs, bi, actual);
        }

        printf("OUTPUT\n");
        printf(" number of predictions:    %lu\n", predictions);
        printf(" number of mispredictions: %lu\n", mispredictions);
        printf(" misprediction rate:       %.2f%%\n", 100.0 * mispredictions / predictions);
        printf("FINAL CHOOSER CONTENTS\n");
        p.printContents();
        printf("FINAL GSHARE CONTENTS\n");
        p.printGshare();
        printf("FINAL BIMODAL CONTENTS\n");
        p.printBimodal();
    }

    return 0;
}

void twobitcounter::inc() {
    if (count == 3) {
        return;
    }
    else {
        count++;
    }
}

void twobitcounter::dec() {
    if (count == 0) {
        return;
    }
    else {
        count--;
    }
}


unsigned long int predictor::getIndex(unsigned long int PC) {
    uint32_t index;
    // bimodal table index
    if (n == 0) {
        index = (PC >> 2) % (1 << m);
    }
    // gshare table index
    else {
        uint32_t trimmed_pc = (PC >> 2) & ((1 << m) - 1);
        uint32_t upper = trimmed_pc >> (m - n);
        uint32_t lower = trimmed_pc & ((1 << (m - n)) - 1);
        index = ((gbhr ^ upper) << (m - n) | lower);
    }
    return index;
}

// prediction generation
bool predictor::predict(unsigned long int index) {
    return table.at(index).count >= 2;
}

// increment/decrement counter at specified index
void predictor::update(unsigned long int index, bool outcome) {
    if (outcome) {
        table.at(index).inc();
    }
    else {
        table.at(index).dec();
    }
}

void predictor::shift(bool outcome) {
    // bitshift
    gbhr = gbhr >> 1;
    // msb insertion
    if (outcome) {
        gbhr = (1 << (n - 1)) | gbhr;
    }
}

void predictor::printContents() {
    for (int i = 0; i < table.size(); i++) {
        printf(" %zu\t%d\n", i, table[i].count);
    }
}

// get index for counters
unsigned long int hybridPredictor::getBranchIndex(unsigned long int PC) {
    return (PC >> 2) % (1 << k);
}

// make overall prediction depending on separate predictions, chosen using counter at index
bool hybridPredictor::overallPredict(bool bimodalprediction, bool gshareprediction, unsigned long int PC) {

    if (counters.at(getBranchIndex(PC)).count >= 2) {
        return gshareprediction;
    }
    else {
        return bimodalprediction;
    }
}

// bimodal prediction
bool hybridPredictor::predictBimodal(unsigned long int PC) {
    return bimodal.predict(bimodal.getIndex(PC));
}

// gshare prediction
bool hybridPredictor::predictGshare(unsigned long int PC) {
    return gshare.predict(gshare.getIndex(PC));
}

// update separate predictors
void hybridPredictor::updatePredictors(unsigned long int PC, bool outcome) {
    if (counters.at(getBranchIndex(PC)).count >= 2) {
        gshare.update(gshare.getIndex(PC), outcome);
    }
    else {
        bimodal.update(bimodal.getIndex(PC), outcome);
    }
    gshare.shift(outcome);
}

// update counter
void hybridPredictor::update(unsigned long int brIndex, bool gshareprediction, bool bimodalprediction, bool outcome) {
    if (gshareprediction == bimodalprediction) {
        return;
    }
    else if (gshareprediction == outcome) {
        counters.at(brIndex).inc();
    }
    else {
        counters.at(brIndex).dec();
    }
}

void hybridPredictor::printContents() {
    for (int i = 0; i < counters.size(); i++) {
        printf(" %zu\t%d\n", i, counters[i].count);
    }
}

void hybridPredictor::printGshare() {
    gshare.printContents();
}

void hybridPredictor::printBimodal() {
    bimodal.printContents();
}