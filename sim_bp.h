#ifndef SIM_BP_H
#define SIM_BP_H

#include <cstdint>
#include <vector>

typedef struct bp_params{
    unsigned long int K;
    unsigned long int M1;
    unsigned long int M2;
    unsigned long int N;
    char*             bp_name;
}bp_params;

// Put additional data structures here as per your requirement

// saturating counter, limits to (0, 3)
class twobitcounter {
    public: 
        uint8_t count;

        twobitcounter(uint8_t start) {
            count = start;
        }

        void inc();

        void dec();
};

// predictor class for gshare and bimodal
class predictor {
    uint16_t m;
    uint16_t n;
    uint32_t gbhr;
    std::vector<twobitcounter> table;

    public:

        predictor(uint16_t in_m, uint16_t in_n) {
            m = in_m;
            n = in_n;
            gbhr = 0;
            table.assign(1 << m, twobitcounter(2));
        }

        // gets the index used in the table
        unsigned long int getIndex(unsigned long int PC);

        // make a prediction
        bool predict(unsigned long int index);

        // update table based on outcome
        void update(unsigned long int index, bool outcome);

        // gshare bitshift and outcome msb insertion
        void shift(bool outcome);
    
        // prints table contents
        void printContents();
};

class hybridPredictor {
    predictor bimodal;
    predictor gshare;
    uint32_t k;
    std::vector<twobitcounter> counters;

    public:

        hybridPredictor(unsigned long int K, unsigned long int M1, unsigned long int M2, unsigned long int N) 
            : bimodal(M2, 0), gshare(M1, N) {
            k = K;
            counters.assign(1 << K, twobitcounter(1));
        }

        // gets the branch index for indexing the counters vector
        unsigned long int getBranchIndex(unsigned long int PC);

        // make an overall prediction
        bool overallPredict(bool bimodalprediction, bool gshareprediction, unsigned long int PC);

        // bimodal prediction
        bool predictBimodal(unsigned long int PC);

        // gshare prediction
        bool predictGshare(unsigned long int PC);

        // update separate predictors
        void updatePredictors(unsigned long int PC, bool outcome);

        // update counter
        void update(unsigned long int brIndex, bool gshareprediction, bool bimodalprediction, bool outcome);

        // print print counter contents
        void printContents();

        // print gshare contents
        void printGshare();

        // print bimodal contents
        void printBimodal();
};

#endif
